import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useLocation } from 'react-router-dom';
import TaskContextMenu from '../TaskContextMenu';
import type { Task } from '../../types';

const mocks = vi.hoisted(() => ({
  isHost: vi.fn(),
  handleStart: vi.fn(),
  updateTaskData: vi.fn(),
  deleteTaskData: vi.fn(),
  refreshTasks: vi.fn(),
  addTask: vi.fn(),
  selectTask: vi.fn(),
}));

vi.mock('../../services/focusHost', () => ({ isFocusShieldHost: mocks.isHost }));
vi.mock('../../contexts/FocusContext', () => ({
  useOptionalFocus: () => ({ handleStart: mocks.handleStart }),
}));
vi.mock('../../contexts/TaskContext', () => ({
  useTaskContext: () => ({
    updateTaskData: mocks.updateTaskData,
    deleteTaskData: mocks.deleteTaskData,
    refreshTasks: mocks.refreshTasks,
    addTask: mocks.addTask,
    selectTask: mocks.selectTask,
    tasks: [],
  }),
}));
vi.mock('../../api/list', () => ({ getLists: vi.fn(async () => ({ lists: [] })) }));
vi.mock('../../api/tag', () => ({ getTags: vi.fn(async () => ({ tags: [] })) }));
vi.mock('../../api/task', () => ({
  duplicateTask: vi.fn(),
  restoreTask: vi.fn(),
  permanentDeleteTask: vi.fn(),
  moveTask: vi.fn(),
}));
vi.mock('../../utils/antdApp', () => ({
  message: { success: vi.fn(), error: vi.fn(), info: vi.fn() },
  modalApi: { confirm: vi.fn() },
}));

const baseTask: Task = {
  id: 'task-ctx-1',
  title: '右键菜单专注任务',
  description: '',
  content: '',
  status: 'pending',
  priority: 0,
  child_ids: [],
  user_id: 'user-1',
  is_pinned: false,
  tags: [],
  order: 0,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const LocationProbe = () => {
  const location = useLocation();
  return <output data-testid="location">{location.pathname}{location.search}</output>;
};

describe('TaskContextMenu hosted focus', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('starts hosted focus directly and stays on the current route when hosted', async () => {
    mocks.isHost.mockReturnValue(true);
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={['/?list_id=work']}>
        <TaskContextMenu task={baseTask} onClose={onClose} />
        <LocationProbe />
      </MemoryRouter>,
    );

    await user.hover(screen.getByText('开始专注'));
    const pomodoroItem = await screen.findByText('开始番茄专注');
    await user.click(pomodoroItem);

    await waitFor(() => expect(mocks.handleStart).toHaveBeenCalledExactlyOnceWith(baseTask.id));
    expect(onClose).toHaveBeenCalledOnce();
    expect(screen.getByTestId('location').textContent).toBe('/?list_id=work');
  });

  it('navigates to /pomodoro when not running in FocusShield host', async () => {
    mocks.isHost.mockReturnValue(false);
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={['/?list_id=work']}>
        <TaskContextMenu task={baseTask} onClose={onClose} />
        <LocationProbe />
      </MemoryRouter>,
    );

    await user.hover(screen.getByText('开始专注'));
    const pomodoroItem = await screen.findByText('开始番茄专注');
    await user.click(pomodoroItem);

    await waitFor(() =>
      expect(screen.getByTestId('location').textContent).toBe(`/pomodoro?task_id=${baseTask.id}&mode=pomodoro`),
    );
    expect(mocks.handleStart).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledOnce();
  });
});
