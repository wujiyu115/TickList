import React, { useEffect, useState } from 'react';
import { Input, Modal } from 'antd';
import { LockOutlined } from '@ant-design/icons';
import { message } from '../utils/antdApp';
import { unlockNoteFolder } from '../api/note';
import type { NoteFolder } from '../types';

interface NoteUnlockModalProps {
  open: boolean;
  /** 需要解锁的文件夹（必须是自身设置了密码的文件夹） */
  folder: NoteFolder | null;
  onCancel: () => void;
  onUnlocked: (folderId: string) => void;
}

const extractErrorMessage = (error: unknown, fallback: string): string => {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  return typeof detail === 'string' && detail ? detail : fallback;
};

const NoteUnlockModal: React.FC<NoteUnlockModalProps> = ({ open, folder, onCancel, onUnlocked }) => {
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (open) {
      setPassword('');
      setLoading(false);
    }
  }, [open, folder?.id]);

  const handleSubmit = async () => {
    if (!folder) return;
    if (!password) {
      message.warning('请输入访问密码');
      return;
    }
    setLoading(true);
    try {
      await unlockNoteFolder(folder.id, password);
      message.success('已解锁');
      setPassword('');
      onUnlocked(folder.id);
    } catch (error) {
      message.error(extractErrorMessage(error, '密码错误，请重试'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        <span>
          <LockOutlined style={{ marginRight: 8 }} />
          解锁「{folder?.name || ''}」
        </span>
      }
      okText="解锁"
      cancelText="取消"
      confirmLoading={loading}
      onOk={handleSubmit}
      onCancel={onCancel}
      destroyOnHidden
      centered
    >
      <div style={{ marginBottom: 12, fontSize: 13, color: 'var(--ant-color-text-secondary)' }}>
        该文件夹已设置访问密码，请输入密码查看其中的笔记。
      </div>
      <Input.Password
        autoFocus
        value={password}
        placeholder="请输入访问密码"
        onChange={(event) => setPassword(event.target.value)}
        onPressEnter={handleSubmit}
      />
    </Modal>
  );
};

export default NoteUnlockModal;