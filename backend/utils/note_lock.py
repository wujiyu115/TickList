# -*- coding: utf-8 -*-
"""笔记文件夹访问密码：密码校验、解锁令牌、锁定范围计算

设计要点：
- 文件夹可设置访问密码（bcrypt 哈希存 note_folders.password_hash）。
- 锁定具有继承性：某文件夹设置了密码，其所有子孙文件夹同样视为锁定。
- 解锁通过一次性校验换取一个带签名的短期令牌（JWT，type=note_unlock），
  后续读笔记时把令牌放进 X-Note-Unlock 请求头，服务端无状态校验。
- 只有当笔记所在文件夹的全部「锁定祖先」都拿到有效令牌时，笔记内容才可见。
"""

import hashlib
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional, Set

from jose import JWTError, jwt

from config.config_loader import config
from utils.auth_utils import hash_password, verify_password

_jwt_config = config.get_jwt_config()
SECRET_KEY = _jwt_config['secret_key']
ALGORITHM = _jwt_config['algorithm']

UNLOCK_TOKEN_TYPE = 'note_unlock'
UNLOCK_TOKEN_HOURS = 12

# 解锁令牌通过请求头传递（多个令牌用逗号分隔）
UNLOCK_HEADER = 'X-Note-Unlock'


def hash_folder_password(password: str) -> str:
    """生成文件夹访问密码哈希"""
    return hash_password(password)


def verify_folder_password(password: str, password_hash: Optional[str]) -> bool:
    """校验文件夹访问密码"""
    if not password or not password_hash:
        return False
    try:
        return bool(verify_password(password, password_hash))
    except Exception:
        return False


def password_fingerprint(password_hash: Optional[str]) -> str:
    """密码指纹：令牌绑定当前密码哈希，改密/取消密码后旧令牌自动失效"""
    if not password_hash:
        return ''
    return hashlib.sha256(password_hash.encode('utf-8')).hexdigest()[:16]


def create_unlock_token(
    user_id: str,
    folder_id: str,
    password_hash: str,
    hours: int = UNLOCK_TOKEN_HOURS
) -> str:
    """为已解锁的文件夹签发令牌"""
    payload = {
        'sub': user_id,
        'folder_id': folder_id,
        'fp': password_fingerprint(password_hash),
        'type': UNLOCK_TOKEN_TYPE,
        'exp': datetime.utcnow() + timedelta(hours=hours),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def parse_unlock_tokens(raw_header: Optional[str], user_id: str) -> Dict[str, str]:
    """从请求头解析出 {文件夹ID: 密码指纹}"""
    unlocked: Dict[str, str] = {}
    if not raw_header:
        return unlocked
    for token in str(raw_header).split(','):
        token = token.strip()
        if not token:
            continue
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            continue
        if payload.get('type') != UNLOCK_TOKEN_TYPE:
            continue
        if payload.get('sub') != user_id:
            continue
        folder_id = payload.get('folder_id')
        if folder_id:
            unlocked[folder_id] = payload.get('fp') or ''
    return unlocked


def resolve_unlocked_folder_ids(folders: Iterable[Dict], parsed_tokens: Dict[str, str]) -> Set[str]:
    """过滤出真正仍然有效的解锁令牌对应的文件夹（密码变更后指纹对不上）"""
    folder_map = build_folder_map(folders)
    unlocked: Set[str] = set()
    for folder_id, fingerprint in (parsed_tokens or {}).items():
        folder = folder_map.get(folder_id)
        if folder is None:
            continue
        if not folder.get('password_hash'):
            continue
        if fingerprint == password_fingerprint(folder['password_hash']):
            unlocked.add(folder_id)
    return unlocked


def build_folder_map(folders: Iterable[Dict]) -> Dict[str, Dict]:
    return {folder['id']: folder for folder in folders}


def ancestors_of(folder_id: str, folder_map: Dict[str, Dict]) -> List[Dict]:
    """返回由外到内的祖先文件夹（不含自身），自动防止脏数据造成的环"""
    chain: List[Dict] = []
    # 从自身开始登记，避免脏数据（父子互指）造成的环
    seen: Set[str] = {folder_id}
    current = folder_map.get(folder_id)
    while current is not None:
        parent_id = current.get('parent_id')
        if not parent_id or parent_id in seen:
            break
        seen.add(parent_id)
        parent = folder_map.get(parent_id)
        if parent is None:
            break
        chain.append(parent)
        current = parent
    chain.reverse()
    return chain


def locked_ancestors(folder_id: str, folders: Iterable[Dict], include_self: bool = True) -> List[Dict]:
    """返回由外到内、设置了密码的祖先文件夹（默认含自身）"""
    folder_map = build_folder_map(folders)
    chain = [folder for folder in ancestors_of(folder_id, folder_map) if folder['id'] != folder_id]
    if include_self:
        folder = folder_map.get(folder_id)
        if folder is not None:
            chain = chain + [folder]
    return [folder for folder in chain if folder.get('password_hash')]


def folder_is_locked(folder_id: str, folders: Iterable[Dict]) -> bool:
    """文件夹自身或任一祖先设置了密码即视为锁定"""
    return bool(locked_ancestors(folder_id, folders))


def hidden_folder_ids(folders: Iterable[Dict], unlocked: Optional[Set[str]] = None) -> Set[str]:
    """计算当前仍应隐藏笔记的文件夹 ID 集合

    规则：文件夹自身或任一祖先设置了密码，且这些锁定文件夹并未全部解锁。
    """
    folder_list = list(folders)
    folder_map = build_folder_map(folder_list)
    unlocked = unlocked or set()
    memo: Dict[str, bool] = {}

    def is_hidden(folder_id: str, visited: Set[str]) -> bool:
        cached = memo.get(folder_id)
        if cached is not None:
            return cached
        folder = folder_map.get(folder_id)
        if folder is None:
            return False
        own_lock = bool(folder.get('password_hash')) and folder_id not in unlocked
        parent_id = folder.get('parent_id')
        parent_lock = False
        if parent_id and parent_id in folder_map and parent_id not in visited:
            parent_lock = is_hidden(parent_id, visited | {folder_id})
        result = own_lock or parent_lock
        memo[folder_id] = result
        return result

    return {folder_id for folder_id in folder_map if is_hidden(folder_id, set())}


def first_locked_ancestor(folder_id: str, folders: Iterable[Dict], unlocked: Optional[Set[str]] = None) -> Optional[Dict]:
    """返回最外层仍未解锁的锁定文件夹，用于前端提示输入密码"""
    unlocked = unlocked or set()
    for folder in locked_ancestors(folder_id, folders):
        if folder['id'] not in unlocked:
            return folder
    return None


def locked_folder_ids_for_user(user_id: str, unlocked: Optional[Set[str]] = None) -> List[str]:
    """取该用户当前仍需隐藏笔记的文件夹 ID（供 AI 等无解锁令牌的场景使用）"""
    from database.dao.note_folder_dao import note_folder_dao

    folders = note_folder_dao.get_user_folders(
        user_id=user_id, parent_id=None, skip=0, limit=2000
    )
    if not any(folder.get('password_hash') for folder in folders):
        return []
    return sorted(hidden_folder_ids(folders, set(unlocked or set())))


def note_is_locked(note: Optional[Dict], user_id: str) -> bool:
    """笔记是否位于未解锁的加密文件夹"""
    if not note:
        return False
    folder_id = note.get('folder_id')
    if not folder_id:
        return False
    return folder_id in set(locked_folder_ids_for_user(user_id))
