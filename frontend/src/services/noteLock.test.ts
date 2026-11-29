import { describe, it, expect, beforeEach } from 'vitest';
import type { NoteFolder } from '../types';
import {
  clearAllUnlockTokens,
  clearUnlockToken,
  getLockedAncestors,
  getMissingLockedAncestors,
  getUnlockHeaderValue,
  getUnlockToken,
  isFolderLocked,
  setUnlockToken,
} from './noteLock';

const folder = (id: string, parentId: string | null, isLocked = false): NoteFolder => ({
  id,
  name: id,
  user_id: 'u1',
  parent_id: parentId,
  color: '#1677ff',
  order: 0,
  is_locked: isLocked,
  created_at: '',
  updated_at: '',
});

const folders: NoteFolder[] = [
  folder('root-locked', null, true),
  folder('child', 'root-locked'),
  folder('grandchild', 'child'),
  folder('other', null),
  folder('inner-locked', 'other', true),
  folder('inner-child', 'inner-locked'),
];

describe('noteLock', () => {
  beforeEach(() => {
    clearAllUnlockTokens();
  });

  it('未设置密码的文件夹不算锁定', () => {
    expect(isFolderLocked('other', folders)).toBe(false);
    expect(getLockedAncestors('other', folders)).toEqual([]);
  });

  it('锁定关系沿祖先继承，由外到内返回', () => {
    expect(isFolderLocked('grandchild', folders)).toBe(true);
    expect(getLockedAncestors('grandchild', folders).map(f => f.id)).toEqual(['root-locked']);
  });

  it('自身与祖先都设置密码时两者都需解锁', () => {
    const nested = [folder('p', null, true), folder('c', 'p', true)];
    expect(getLockedAncestors('c', nested).map(f => f.id)).toEqual(['p', 'c']);
    expect(getMissingLockedAncestors('c', nested).map(f => f.id)).toEqual(['p', 'c']);
  });

  it('解锁后不再要求密码', () => {
    setUnlockToken('root-locked', 'token-a');
    expect(getMissingLockedAncestors('grandchild', folders)).toEqual([]);
    expect(getUnlockToken('root-locked')).toBe('token-a');
  });

  it('请求头按已解锁文件夹拼接令牌', () => {
    setUnlockToken('root-locked', 'token-a');
    setUnlockToken('inner-locked', 'token-b');
    const header = getUnlockHeaderValue().split(',').sort();
    expect(header).toEqual(['token-a', 'token-b']);
  });

  it('清除单个令牌只影响该文件夹', () => {
    setUnlockToken('root-locked', 'token-a');
    setUnlockToken('other-locked', 'token-c');
    clearUnlockToken('root-locked');
    expect(getUnlockToken('root-locked')).toBeUndefined();
    expect(getUnlockToken('other-locked')).toBe('token-c');
    expect(getMissingLockedAncestors('child', folders).map(f => f.id)).toEqual(['root-locked']);
  });

  it('脏数据形成环时不会死循环且不重复', () => {
    const cyclic = [folder('a', 'b', true), folder('b', 'a', true)];
    const ids = getLockedAncestors('a', cyclic).map(f => f.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toContain('a');
  });
});