import type { NoteFolder } from '../types';

// 笔记文件夹解锁令牌缓存
// - 后端在文件夹设置访问密码后，其笔记默认不可见；
// - 校验密码成功后后端返回带签名的短期令牌，前端存在 sessionStorage，
//   由 api 请求拦截器放到 X-Note-Unlock 请求头里；
// - 关闭标签页 / 退出登录后令牌自然失效。
const STORAGE_KEY = 'note_unlock_tokens';

type TokenMap = Record<string, string>;

function readTokens(): TokenMap {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return {};
    return parsed as TokenMap;
  } catch {
    return {};
  }
}

function writeTokens(tokens: TokenMap) {
  try {
    if (Object.keys(tokens).length === 0) {
      sessionStorage.removeItem(STORAGE_KEY);
      return;
    }
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
  } catch {
    // 忽略存储异常（隐私模式等），仅影响本次会话的免密体验
  }
}

export function getUnlockToken(folderId: string): string | undefined {
  return readTokens()[folderId];
}

export function setUnlockToken(folderId: string, token: string) {
  const tokens = readTokens();
  tokens[folderId] = token;
  writeTokens(tokens);
}

export function clearUnlockToken(folderId: string) {
  const tokens = readTokens();
  if (!(folderId in tokens)) return;
  delete tokens[folderId];
  writeTokens(tokens);
}

export function clearAllUnlockTokens() {
  writeTokens({});
}

/** 组装给后端 X-Note-Unlock 请求头的值（多个令牌逗号分隔） */
export function getUnlockHeaderValue(): string {
  return Object.values(readTokens()).filter(Boolean).join(',');
}

/** 由外到内返回该文件夹所有锁定祖先（含自身） */
export function getLockedAncestors(folderId: string, folders: NoteFolder[]): NoteFolder[] {
  const folderMap = new Map(folders.map(folder => [folder.id, folder]));
  const self = folderMap.get(folderId);
  const chain: NoteFolder[] = [];
  // 从自身开始登记，避免脏数据（父子互指）造成重复
  const seen = new Set<string>([folderId]);

  let current = self;
  while (current?.parent_id && !seen.has(current.parent_id)) {
    seen.add(current.parent_id);
    const parent = folderMap.get(current.parent_id);
    if (!parent) break;
    chain.push(parent);
    current = parent;
  }
  chain.reverse();

  const locked = chain.filter(folder => folder.is_locked && folder.id !== folderId);
  if (self?.is_locked) locked.push(self);
  return locked;
}

/** 该文件夹是否处于锁定状态（自身或祖先设置了密码） */
export function isFolderLocked(folderId: string, folders: NoteFolder[]): boolean {
  return getLockedAncestors(folderId, folders).length > 0;
}

/** 仍需输入密码的锁定文件夹（目前会话里还没拿到有效令牌的） */
export function getMissingLockedAncestors(folderId: string, folders: NoteFolder[]): NoteFolder[] {
  return getLockedAncestors(folderId, folders).filter(folder => !getUnlockToken(folder.id));
}