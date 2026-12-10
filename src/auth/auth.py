import os
import jwt
from ldap3 import Server, Connection, ALL, SUBTREE, SIMPLE
import re
import secrets
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
from enum import Enum
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from ..resources.database import get_app_db_session
from ..models.refresh_token import RefreshToken

load_dotenv()

# --- Configurações --- 
JWT_SECRET = os.getenv("JWT_SECRET", "super-secret-key-change-in-production")
JWT_EXP_HOURS = int(os.getenv("JWT_EXP_HOURS", 24))
REFRESH_TOKEN_EXP_DAYS = int(os.getenv("REFRESH_TOKEN_EXP_DAYS", 30))
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

# =====================================================================
# RF002 - PERFIS DE ACESSO (AD groups -> Perfil do sistema)
# =====================================================================
# TODO_LAB_2026-12-04: Confirmar no lab:
# 1) Quem executa Congelação e Macroscopia? Patologista sozinho ou Residente junto?
# 2) Papel exato do Tecnico Administrativo no fluxo?
# Hoje provisório abaixo. Amanhã é só mexer em PERMISSOES_POR_PERFIL,
# nenhuma rota precisa mudar.

class Perfil(str, Enum):
    RECEPCIONISTA = "Recepcionista"
    TECNICO_ADMINISTRATIVO = "Tecnico Administrativo"
    TECNICO_LABORATORIO = "Tecnico de Laboratorio"
    MEDICO_PATOLOGISTA = "Medico Patologista"
    MEDICO_RESIDENTE = "Medico Residente"
    ADMIN = "Admin"

# Grupo do AD -> Perfil. Ajustar com os nomes reais dos grupos do HCPE.
PERFIL_POR_GRUPO = {
    "GLO-SEC-HCPE-SETISD": Perfil.ADMIN,
    "GLO-AP-RECEPCAO": Perfil.RECEPCIONISTA,
    "GLO-AP-TEC-ADMIN": Perfil.TECNICO_ADMINISTRATIVO,
    "GLO-AP-TEC-LAB": Perfil.TECNICO_LABORATORIO,
    "GLO-AP-PATOLOGISTA": Perfil.MEDICO_PATOLOGISTA,
    "GLO-AP-RESIDENTE": Perfil.MEDICO_RESIDENTE,
}

# Permissão por perfil. É AQUI que preenche a lacuna amanhã.
PERMISSOES_POR_PERFIL = {
    Perfil.ADMIN: {"*"},
    Perfil.RECEPCIONISTA: {"recebimento.criar", "recebimento.listar", "arquivo.fichas"},
    Perfil.TECNICO_ADMINISTRATIVO: {"cadastro.auxiliar", "arquivo.fichas"},
    Perfil.TECNICO_LABORATORIO: {"processamento.executar", "arquivo.pecas"},
    Perfil.MEDICO_PATOLOGISTA: {"macroscopia.executar", "congelacao.executar", "microscopia.laudar", "ihq.laudar"},
    Perfil.MEDICO_RESIDENTE: {"macroscopia.executar", "congelacao.executar", "microscopia.elaborar"},
}

# Perfil local (usuarios_perfis, atribuído na Administração) -> Perfil de permissão.
# MACROSCOPISTA ainda não tem permissões próprias; segue só com as do grupo do AD.
PERFIL_POR_PERFIL_LOCAL = {
    "ADMIN_SETOR": Perfil.ADMIN,
    "RECEPCAO": Perfil.RECEPCIONISTA,
    "TECNICO": Perfil.TECNICO_LABORATORIO,
    "CITOTECNICO": Perfil.TECNICO_LABORATORIO,
    "RESIDENTE": Perfil.MEDICO_RESIDENTE,
    "PATOLOGISTA": Perfil.MEDICO_PATOLOGISTA,
}

def get_perfis(current_user: dict) -> list[Perfil]:
    """Perfis do usuário: os dos grupos do AD e, se houver, o perfil local da Administração."""
    grupos = current_user.get("groups", [])
    perfis = [PERFIL_POR_GRUPO[g] for g in grupos if g in PERFIL_POR_GRUPO]
    local = PERFIL_POR_PERFIL_LOCAL.get(current_user.get("perfil_local") or "")
    if local is not None and local not in perfis:
        perfis.append(local)
    return perfis

def require_permission(*permitidas: str):
    """Bloqueia a rota com 403 se o perfil do token não tem a permissão."""
    def _checker(current_user: dict = Depends(oauth2_scheme)):
        # decode_token é chamado via Depends abaixo para não quebrar a ordem
        return current_user
    # Implementação real usando auth_handler.decode_token
    def _checker_real(current_user: dict = Depends(lambda: None)):
        pass
    return _checker

# --- Interface e Implementações de Provedor de Autenticação ---

class AuthProviderInterface(ABC):
    """Interface para provedores de autenticação."""
    @abstractmethod
    def authenticate_user(self, username, password) -> dict:
        pass

    @abstractmethod
    def search_user(self, username: str) -> dict:
        pass

    @abstractmethod
    def search_users_by_name(self, nome: str, limite: int = 20) -> list:
        """Busca usuários do AD pelo nome (ou parte do login), no formato de `search_user`."""
        pass

def _sem_acentos(texto: str) -> str:
    """Minúsculas e sem acentos, para comparar nomes."""
    import unicodedata
    normalizado = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in normalizado if not unicodedata.combining(c)).lower()

class MockAuthProvider(AuthProviderInterface):
    """Provedor de autenticação mock para desenvolvimento offline."""
    # Usuários mock para apresentar o RF002 no Swagger: senha = "admin" para todos
    MOCK_USERS = {
        "admin": {"displayName": ["Mock Admin"], "groups": ["GLO-SEC-HCPE-SETISD", "Users"], "email": "admin@mock.com"},
        "recepcionista": {"displayName": ["Mock Recepcionista"], "groups": ["GLO-AP-RECEPCAO"], "email": "recepcionista@mock.com"},
        "tec.admin": {"displayName": ["Mock Tec Admin"], "groups": ["GLO-AP-TEC-ADMIN"], "email": "tec.admin@mock.com"},
        "tec.lab": {"displayName": ["Mock Tec Lab"], "groups": ["GLO-AP-TEC-LAB"], "email": "tec.lab@mock.com"},
        "patologista": {"displayName": ["Mock Patologista"], "groups": ["GLO-AP-PATOLOGISTA"], "email": "patologista@mock.com"},
        "residente": {"displayName": ["Mock Residente"], "groups": ["GLO-AP-RESIDENTE"], "email": "residente@mock.com"},
    }

    # Diretório fictício do AD para a busca na Administração (só desenvolvimento offline).
    MOCK_DIRECTORY = {
        "joao.silva": {"displayName": "João da Silva", "department": "UTI Adulto / HC-UFPE"},
        "maria.souza": {"displayName": "Maria Souza", "department": "Bloco Cirúrgico / HC-UFPE"},
        "ana.ribeiro": {"displayName": "Ana Ribeiro", "department": "Anatomia Patológica / HC-UFPE"},
        "bruno.alves": {"displayName": "Bruno Alves", "department": "Anatomia Patológica / HC-UFPE"},
        "lia.monteiro": {"displayName": "Lia Monteiro", "department": "Anatomia Patológica / HC-UFPE"},
        "julia.prado": {"displayName": "Dra. Júlia Prado", "department": "Anatomia Patológica / HC-UFPE"},
        "igor.matos": {"displayName": "Dr. Igor Matos", "department": "Anatomia Patológica / HC-UFPE"},
        "renato.lins": {"displayName": "Dr. Renato Lins", "department": "Anatomia Patológica / HC-UFPE"},
        "marcos.vieira": {"displayName": "Marcos Vieira", "department": "Anatomia Patológica / HC-UFPE"},
    }

    def _do_diretorio(self, login: str) -> dict:
        """Usuário do diretório fictício no formato de `search_user`."""
        if login in self.MOCK_USERS:
            u = self.MOCK_USERS[login]
            return {"exists": True, "username": login, "displayName": u["displayName"][0], "email": u["email"], "department": "Anatomia Patológica / HC-UFPE"}
        u = self.MOCK_DIRECTORY[login]
        return {"exists": True, "username": login, "displayName": u["displayName"], "email": f"{login}@ebserh.gov.br", "department": u["department"]}

    def search_users_by_name(self, nome: str, limite: int = 20) -> list:
        termo = _sem_acentos(nome.strip())
        if not termo:
            return []
        logins = list(self.MOCK_USERS) + list(self.MOCK_DIRECTORY)
        achados = [self._do_diretorio(login) for login in logins]
        achados = [u for u in achados if termo in _sem_acentos(u["displayName"]) or termo in u["username"]]
        return sorted(achados, key=lambda u: _sem_acentos(u["displayName"]))[:limite]

    def authenticate_user(self, username, password) -> dict:
        print("--- Using Mock Authentication ---")
        if username in self.MOCK_USERS and password == "admin":
            u = self.MOCK_USERS[username]
            return {"username": username, **u}
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid mock credentials")

    def search_user(self, username: str) -> dict:
        clean_username = username.strip().lower()
        if clean_username in self.MOCK_USERS or clean_username in self.MOCK_DIRECTORY:
            return self._do_diretorio(clean_username)
        if "." in clean_username:
            parts = clean_username.split(".")
            return {"exists": True, "username": clean_username, "displayName": " ".join([p.capitalize() for p in parts]), "email": f"{clean_username}@ebserh.gov.br", "department": "Unidade Hospitalar / HC-UFPE"}
        return {"exists": False, "username": username, "displayName": "", "email": "", "department": ""}

class ActiveDirectoryAuthProvider(AuthProviderInterface):
    """Provedor de autenticação real usando LDAP/Active Directory (ldap3)."""
    def __init__(self):
        self.ad_url = os.getenv("AD_URL")
        self.ad_basedn = os.getenv("AD_BASEDN")
        self.ad_bind_user = os.getenv("AD_BIND_USER")
        self.ad_bind_password = os.getenv("AD_BIND_PASSWORD")
        if not self.ad_url or not self.ad_basedn:
            raise RuntimeError("Active Directory is not configured. Check .env file.")

    def authenticate_user(self, username, password) -> dict:
        print(f"--- Starting AD Authentication (ldap3) for user: {username} ---")
        try:
            server = Server(self.ad_url, get_info=ALL)
            user_bind_dn = f"EBSERHNET\\{username}"
            conn = Connection(server, user=user_bind_dn, password=password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            conn.bind()
            search_conn = conn
            if self.ad_bind_user and self.ad_bind_password:
                search_conn = Connection(server, user=self.ad_bind_user, password=self.ad_bind_password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
                search_conn.bind()
            search_filter = f"(&(objectClass=user)(sAMAccountName={username}))"
            search_conn.search(self.ad_basedn, search_filter, search_scope=SUBTREE, attributes=['*'])
            if not search_conn.entries:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User found during bind but search returned no data.")
            user_entry = search_conn.entries[0]
            user_info = {"username": username}
            groups = []
            allowed_attrs = {'displayName': 'displayName','mail': 'email','title': 'title','department': 'department','employeeNumber': 'employeeNumber','givenName': 'givenName','userPrincipalName': 'userPrincipalName'}
            for attr_name in user_entry.entry_attributes:
                value = user_entry[attr_name].value
                attr_lower = attr_name.lower()
                if attr_lower == 'memberof':
                    raw_groups = value if isinstance(value, list) else [value]
                    for group_dn in raw_groups:
                        match = re.match(r'CN=([^,]+)', group_dn)
                        if match:
                            groups.append(match.group(1))
                    user_info['groups'] = groups
                elif attr_name in allowed_attrs:
                    if isinstance(value, list):
                        user_info[allowed_attrs[attr_name]] = [str(v) for v in value]
                    else:
                        user_info[allowed_attrs[attr_name]] = [str(value)] if value is not None else []
            if 'groups' not in user_info:
                user_info['groups'] = []
            if search_conn != conn:
                search_conn.unbind()
            conn.unbind()
            print(f"--- AD Authentication successful for user: {username}. ---")
            return user_info
        except Exception as e:
            error_str = str(e)
            if "invalidCredentials" in error_str:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
            elif "server not available" in error_str.lower():
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AD server is down or unreachable")
            else:
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"AD error: {e}")

    def search_user(self, username: str) -> dict:
        print(f"--- Searching AD User info (ldap3) for: {username} ---")
        try:
            server = Server(self.ad_url, get_info=ALL)
            if self.ad_bind_user and self.ad_bind_password:
                conn = Connection(server, user=self.ad_bind_user, password=self.ad_bind_password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            else:
                conn = Connection(server, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            conn.bind()
            search_filter = f"(&(objectClass=user)(sAMAccountName={username}))"
            conn.search(self.ad_basedn, search_filter, search_scope=SUBTREE, attributes=['displayName', 'mail', 'department', 'title', 'sAMAccountName'])
            if not conn.entries:
                conn.unbind()
                return {"exists": False, "username": username, "displayName": "", "email": "", "department": ""}
            entry = conn.entries[0]
            display_name = str(entry.displayName.value) if 'displayName' in entry and entry.displayName.value else username
            email = str(entry.mail.value) if 'mail' in entry and entry.mail.value else ""
            department = str(entry.department.value) if 'department' in entry and entry.department.value else "HC-UFPE / EBSERH"
            conn.unbind()
            return {"exists": True, "username": username, "displayName": display_name, "email": email, "department": department}
        except Exception as e:
            print(f"Error searching AD for user {username}: {e}")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Falha ao consultar Active Directory: {e}")

    def search_users_by_name(self, nome: str, limite: int = 20) -> list:
        from ldap3.utils.conv import escape_filter_chars
        termo = escape_filter_chars(nome.strip())
        if not termo:
            return []
        try:
            server = Server(self.ad_url, get_info=ALL)
            if self.ad_bind_user and self.ad_bind_password:
                conn = Connection(server, user=self.ad_bind_user, password=self.ad_bind_password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            else:
                conn = Connection(server, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            conn.bind()
            search_filter = f"(&(objectClass=user)(|(displayName=*{termo}*)(sAMAccountName=*{termo}*)))"
            conn.search(self.ad_basedn, search_filter, search_scope=SUBTREE, attributes=['displayName', 'mail', 'department', 'sAMAccountName'], size_limit=limite)
            achados = []
            for entry in conn.entries:
                login = str(entry.sAMAccountName.value)
                achados.append({
                    "exists": True,
                    "username": login,
                    "displayName": str(entry.displayName.value) if entry.displayName.value else login,
                    "email": str(entry.mail.value) if entry.mail.value else "",
                    "department": str(entry.department.value) if entry.department.value else "HC-UFPE / EBSERH",
                })
            conn.unbind()
            return achados
        except Exception as e:
            print(f"Error searching AD by name {nome}: {e}")
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Falha ao consultar o Active Directory. Tente novamente.")

# --- AuthHandler Principal ---

class AuthHandler:
    def __init__(self):
        ad_url = os.getenv("AD_URL")
        if ad_url and "ad.domain.local" not in ad_url:
            print("INFO: Using Active Directory authentication.")
            self.provider: AuthProviderInterface = ActiveDirectoryAuthProvider()
        else:
            print("WARNING: AD environment variables not found or template default. Using Mock authentication.")
            self.provider: AuthProviderInterface = MockAuthProvider()

    def authenticate_user(self, username, password):
        return self.provider.authenticate_user(username, password)

    def search_ad_user(self, username: str) -> dict:
        return self.provider.search_user(username)

    def search_ad_users_by_name(self, nome: str, limite: int = 20) -> list:
        return self.provider.search_users_by_name(nome, limite)

    def create_access_token(self, data: dict, expires_delta: timedelta | None = None):
        to_encode = data.copy()
        if 'username' in to_encode:
            to_encode['sub'] = to_encode['username']
        # Anexa os perfis já resolvidos no token para o front e para o require_permission
        try:
            perfis = get_perfis(to_encode)
            to_encode["perfis"] = [p.value for p in perfis]
        except Exception:
            to_encode["perfis"] = []
        expire = datetime.utcnow() + (expires_delta or timedelta(hours=JWT_EXP_HOURS))
        to_encode.update({"exp": int(expire.timestamp())})
        if not JWT_SECRET:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="JWT_SECRET not configured")
        return jwt.encode(to_encode, JWT_SECRET, algorithm="HS256")

    async def create_refresh_token(self, user_id: str, groups: list, db: AsyncSession) -> str:
        refresh_token_string = secrets.token_urlsafe(64)
        expires_at = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXP_DAYS)
        new_refresh_token = RefreshToken(user_id=user_id, token=refresh_token_string, groups=groups, expires_at=expires_at)
        db.add(new_refresh_token)
        await db.commit()
        return refresh_token_string

    async def verify_refresh_token(self, refresh_token: str, db: AsyncSession):
        stmt = select(RefreshToken).where(RefreshToken.token == refresh_token)
        result = await db.execute(stmt)
        token_obj = result.scalar_one_or_none()
        if not token_obj or token_obj.expires_at < datetime.utcnow():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
        return token_obj

    async def invalidate_refresh_token(self, refresh_token: str, db: AsyncSession):
        stmt = delete(RefreshToken).where(RefreshToken.token == refresh_token)
        await db.execute(stmt)
        await db.commit()

    def decode_token(self, token: str = Depends(oauth2_scheme)):
        try:
            if not JWT_SECRET:
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="JWT_SECRET not configured")
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

# Instância única que será usada em toda a aplicação
auth_handler = AuthHandler()

# =====================================================================
# RF002 - Dependências de permissão (usar nas rotas)
# =====================================================================
def require_permission(*permitidas: str):
    def _checker(current_user: dict = Depends(auth_handler.decode_token)):
        perfis = get_perfis(current_user)
        if Perfil.ADMIN in perfis:
            return current_user
        permissoes = set()
        for p in perfis:
            permissoes.update(PERMISSOES_POR_PERFIL.get(p, set()))
        if "*" not in permissoes and not set(permitidas) & permissoes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para este setor")
        return current_user
    return _checker

def require_profile(*perfis_necessarios: Perfil):
    def _checker(current_user: dict = Depends(auth_handler.decode_token)):
        perfis = get_perfis(current_user)
        if Perfil.ADMIN in perfis:
            return current_user
        if not set(perfis_necessarios) & set(perfis):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para este setor")
        return current_user
    return _checker