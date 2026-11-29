# -*- coding: utf-8 -*-

from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Query, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uuid

from middleware.jwt_middleware import get_current_user
from database.dao.note_folder_dao import note_folder_dao
from database.dao.note_dao import note_dao
from models import NoteFolder, Note
from utils.logger import logger
from utils import note_lock

router = APIRouter(prefix="/api", tags=["notes"])

# 笔记文件夹数量上限（用于一次性取回用户的全部文件夹以计算锁定关系）
FOLDER_FETCH_LIMIT = 2000
MIN_FOLDER_PASSWORD_LENGTH = 4


def _all_folders(user_id: str) -> List[dict]:
    """取回用户全部文件夹（含 password_hash，勿直接返回给前端）"""
    return note_folder_dao.get_user_folders(
        user_id=user_id, parent_id=None, skip=0, limit=FOLDER_FETCH_LIMIT
    )


def _folder_public(folder: Optional[dict]) -> Optional[dict]:
    """文件夹序列化：隐藏密码哈希，只暴露 is_locked"""
    if folder is None:
        return None
    data = {key: value for key, value in folder.items() if key != 'password_hash'}
    data['is_locked'] = bool(folder.get('password_hash'))
    return data


def _unlocked_folder_ids(user_id: str, raw_header: Optional[str], folders: Optional[List[dict]] = None) -> set:
    """校验请求头中的解锁令牌，返回仍在有效期内且密码未变更的文件夹 ID"""
    parsed = note_lock.parse_unlock_tokens(raw_header, user_id)
    if not parsed:
        return set()
    if folders is None:
        folders = _all_folders(user_id)
    return note_lock.resolve_unlocked_folder_ids(folders, parsed)


def _hidden_folder_ids(user_id: str, raw_header: Optional[str]) -> List[str]:
    """当前仍未解锁、需要隐藏笔记的文件夹 ID 列表"""
    folders = _all_folders(user_id)
    if not any(folder.get('password_hash') for folder in folders):
        return []
    unlocked = _unlocked_folder_ids(user_id, raw_header, folders)
    return sorted(note_lock.hidden_folder_ids(folders, unlocked))

# ========== Pydantic 请求模型 ==========

class NoteFolderCreate(BaseModel):
    name: str
    parent_id: Optional[str] = None
    color: str = '#1677ff'
    order: int = 0
    # 可选的访问密码，设置后该文件夹（及其子文件夹）下的笔记需要密码才能查看
    password: Optional[str] = None

class NoteFolderUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[str] = None
    color: Optional[str] = None
    order: Optional[int] = None
    # 设置/修改访问密码；传空字符串或 clear_password=True 表示取消密码
    password: Optional[str] = None
    clear_password: bool = False

class NoteFolderUnlockRequest(BaseModel):
    password: str

class NoteCreate(BaseModel):
    title: str
    content: str = ''
    folder_id: Optional[str] = None
    is_pinned: bool = False
    order: int = 0
    tags: List[str] = []

class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    folder_id: Optional[str] = None
    is_pinned: Optional[bool] = None
    color: Optional[str] = None
    order: Optional[int] = None
    tags: Optional[List[str]] = None

class NoteMoveRequest(BaseModel):
    folder_id: Optional[str] = None

class ReorderItem(BaseModel):
    id: str
    order: int

# ========== 文件夹 API ==========

@router.post('/note-folders')
async def create_note_folder(
    data: NoteFolderCreate,
    current_user_id: str = Depends(get_current_user)
):
    """创建笔记文件夹"""
    try:
        password_hash = None
        if data.password:
            if len(data.password) < MIN_FOLDER_PASSWORD_LENGTH:
                raise HTTPException(
                    status_code=400,
                    detail=f'密码长度不能少于 {MIN_FOLDER_PASSWORD_LENGTH} 位'
                )
            password_hash = note_lock.hash_folder_password(data.password)

        folder = NoteFolder(
            id=str(uuid.uuid4()),
            name=data.name,
            user_id=current_user_id,
            parent_id=data.parent_id,
            color=data.color,
            order=data.order,
            password_hash=password_hash
        )
        result = note_folder_dao.create_folder(folder)
        return _folder_public(result)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建笔记文件夹失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'创建笔记文件夹失败: {str(e)}')

@router.get('/note-folders')
async def get_note_folders(
    parent_id: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    current_user_id: str = Depends(get_current_user)
):
    """获取笔记文件夹列表"""
    try:
        folders = note_folder_dao.get_user_folders(
            user_id=current_user_id,
            parent_id=parent_id,
            skip=skip,
            limit=limit
        )
        return {
            'folders': [_folder_public(folder) for folder in folders],
            'total': note_folder_dao.count_user_folders(current_user_id)
        }
    except Exception as e:
        logger.error(f"获取笔记文件夹列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'获取笔记文件夹列表失败: {str(e)}')

@router.put('/note-folders/{folder_id}')
async def update_note_folder(
    folder_id: str,
    data: NoteFolderUpdate,
    current_user_id: str = Depends(get_current_user)
):
    """更新笔记文件夹"""
    try:
        existing = note_folder_dao.get_folder_by_id(current_user_id, folder_id)
        if not existing:
            raise HTTPException(status_code=404, detail='文件夹不存在')
        
        update_data = {}
        for field, value in data.dict(exclude_unset=True).items():
            if field in ('password', 'clear_password'):
                continue
            if value is not None:
                update_data[field] = value

        # 访问密码：clear_password 或空字符串表示取消密码
        if data.clear_password:
            update_data['password_hash'] = None
        elif data.password is not None:
            if data.password == '':
                update_data['password_hash'] = None
            else:
                if len(data.password) < MIN_FOLDER_PASSWORD_LENGTH:
                    raise HTTPException(
                        status_code=400,
                        detail=f'密码长度不能少于 {MIN_FOLDER_PASSWORD_LENGTH} 位'
                    )
                update_data['password_hash'] = note_lock.hash_folder_password(data.password)

        success = note_folder_dao.update_folder(current_user_id, folder_id, update_data)
        if not success:
            raise HTTPException(status_code=500, detail='更新文件夹失败')
        
        updated = note_folder_dao.get_folder_by_id(current_user_id, folder_id)
        return _folder_public(updated)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新笔记文件夹失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'更新笔记文件夹失败: {str(e)}')

@router.delete('/note-folders/{folder_id}')
async def delete_note_folder(
    folder_id: str,
    current_user_id: str = Depends(get_current_user)
):
    """删除笔记文件夹（级联删除子文件夹和笔记）"""
    try:
        success = note_folder_dao.delete_folder(current_user_id, folder_id)
        if not success:
            raise HTTPException(status_code=404, detail='文件夹不存在')
        return {'message': '文件夹已删除'}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除笔记文件夹失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'删除笔记文件夹失败: {str(e)}')

@router.post('/note-folders/reorder')
async def reorder_note_folders(
    items: List[ReorderItem],
    current_user_id: str = Depends(get_current_user)
):
    """批量更新文件夹排序"""
    try:
        for item in items:
            existing = note_folder_dao.get_folder_by_id(current_user_id, item.id)
            if not existing:
                raise HTTPException(status_code=404, detail=f'文件夹 {item.id} 不存在')
            note_folder_dao.update_folder(current_user_id, item.id, {'order': item.order})
        return {'message': '排序已更新'}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量更新文件夹排序失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'批量更新文件夹排序失败: {str(e)}')

# ========== 文件夹访问密码 ==========

@router.post('/note-folders/{folder_id}/unlock')
async def unlock_note_folder(
    folder_id: str,
    data: NoteFolderUnlockRequest,
    current_user_id: str = Depends(get_current_user)
):
    """校验文件夹访问密码，成功后返回解锁令牌（用于 X-Note-Unlock 请求头）"""
    try:
        folder = note_folder_dao.get_folder_by_id(current_user_id, folder_id)
        if not folder:
            raise HTTPException(status_code=404, detail='文件夹不存在')

        if not folder.get('password_hash'):
            raise HTTPException(status_code=400, detail='该文件夹未设置访问密码')

        if not note_lock.verify_folder_password(data.password, folder['password_hash']):
            raise HTTPException(status_code=403, detail='密码错误')

        token = note_lock.create_unlock_token(
            current_user_id, folder_id, folder['password_hash']
        )
        return {
            'folder_id': folder_id,
            'unlock_token': token,
            'expires_in_hours': note_lock.UNLOCK_TOKEN_HOURS,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"解锁笔记文件夹失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'解锁笔记文件夹失败: {str(e)}')

# ========== 笔记 API ==========

@router.post('/notes')
async def create_note(
    data: NoteCreate,
    current_user_id: str = Depends(get_current_user)
):
    """创建笔记"""
    try:
        note = Note(
            id=str(uuid.uuid4()),
            title=data.title,
            content=data.content,
            user_id=current_user_id,
            folder_id=data.folder_id,
            is_pinned=data.is_pinned,
            order=data.order,
            tags=data.tags
        )
        result = note_dao.create_note(note)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建笔记失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'创建笔记失败: {str(e)}')

@router.get('/notes')
async def get_notes(
    folder_id: Optional[str] = Query(None),
    tags: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    x_note_unlock: Optional[str] = Header(None, alias=note_lock.UNLOCK_HEADER),
    current_user_id: str = Depends(get_current_user)
):
    """获取笔记列表（加密文件夹内的笔记仅在解锁后才返回）"""
    try:
        tag_list = None
        if tags:
            tag_list = [t.strip() for t in tags.split(',') if t.strip()]

        hidden_folder_ids = _hidden_folder_ids(current_user_id, x_note_unlock)

        notes = note_dao.get_user_notes(
            user_id=current_user_id,
            folder_id=folder_id,
            tags=tag_list,
            skip=skip,
            limit=limit,
            exclude_folder_ids=hidden_folder_ids
        )
        return {
            'notes': notes,
            'total': note_dao.count_user_notes(
                current_user_id, folder_id, exclude_folder_ids=hidden_folder_ids
            )
        }
    except Exception as e:
        logger.error(f"获取笔记列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'获取笔记列表失败: {str(e)}')

@router.get('/notes/{note_id}')
async def get_note(
    note_id: str,
    x_note_unlock: Optional[str] = Header(None, alias=note_lock.UNLOCK_HEADER),
    current_user_id: str = Depends(get_current_user)
):
    """获取笔记详情（所在文件夹加密且未解锁时返回 403）"""
    note = note_dao.get_note_by_id(current_user_id, note_id)
    if not note:
        raise HTTPException(status_code=404, detail='笔记不存在')

    note_folder_id = note.get('folder_id')
    if note_folder_id:
        folders = _all_folders(current_user_id)
        unlocked = _unlocked_folder_ids(current_user_id, x_note_unlock, folders)
        if note_folder_id in note_lock.hidden_folder_ids(folders, unlocked):
            locked = note_lock.first_locked_ancestor(note_folder_id, folders, unlocked)
            return JSONResponse(
                status_code=403,
                content={
                    'code': 'note_folder_locked',
                    'detail': '该笔记所在文件夹已加密，请输入访问密码',
                    'folder_id': locked['id'] if locked else None,
                }
            )
    return note

@router.put('/notes/{note_id}')
async def update_note(
    note_id: str,
    data: NoteUpdate,
    current_user_id: str = Depends(get_current_user)
):
    """更新笔记"""
    try:
        existing = note_dao.get_note_by_id(current_user_id, note_id)
        if not existing:
            raise HTTPException(status_code=404, detail='笔记不存在')
        
        update_data = {}
        for field, value in data.dict(exclude_unset=True).items():
            if value is not None:
                update_data[field] = value
        
        success = note_dao.update_note(current_user_id, note_id, update_data)
        if not success:
            raise HTTPException(status_code=500, detail='更新笔记失败')
        
        updated = note_dao.get_note_by_id(current_user_id, note_id)
        return updated
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新笔记失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'更新笔记失败: {str(e)}')

@router.delete('/notes/{note_id}')
async def delete_note(
    note_id: str,
    current_user_id: str = Depends(get_current_user)
):
    """删除笔记"""
    try:
        success = note_dao.delete_note(current_user_id, note_id)
        if not success:
            raise HTTPException(status_code=404, detail='笔记不存在')
        return {'message': '笔记已删除'}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除笔记失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'删除笔记失败: {str(e)}')

@router.put('/notes/{note_id}/move')
async def move_note(
    note_id: str,
    data: NoteMoveRequest,
    current_user_id: str = Depends(get_current_user)
):
    """移动笔记到其他文件夹"""
    try:
        existing = note_dao.get_note_by_id(current_user_id, note_id)
        if not existing:
            raise HTTPException(status_code=404, detail='笔记不存在')
        
        # 如果指定了目标文件夹，验证其存在
        if data.folder_id:
            folder = note_folder_dao.get_folder_by_id(current_user_id, data.folder_id)
            if not folder:
                raise HTTPException(status_code=404, detail='目标文件夹不存在')
        
        success = note_dao.move_note(current_user_id, note_id, data.folder_id)
        if not success:
            raise HTTPException(status_code=500, detail='移动笔记失败')
        
        updated = note_dao.get_note_by_id(current_user_id, note_id)
        return updated
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"移动笔记失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'移动笔记失败: {str(e)}')

@router.post('/notes/reorder')
async def reorder_notes(
    items: List[ReorderItem],
    current_user_id: str = Depends(get_current_user)
):
    """批量更新笔记排序"""
    try:
        for item in items:
            existing = note_dao.get_note_by_id(current_user_id, item.id)
            if not existing:
                raise HTTPException(status_code=404, detail=f'笔记 {item.id} 不存在')
            note_dao.update_note(current_user_id, item.id, {'order': item.order})
        return {'message': '排序已更新'}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量更新笔记排序失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f'批量更新笔记排序失败: {str(e)}')
