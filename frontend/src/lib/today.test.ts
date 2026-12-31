import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createTodayTask,
  deleteTodayTask,
  loadTodayTasks,
  parseTaskCommand,
  setTodayTaskCompleted,
} from './today';

const testDate = new Date(2026, 11, 30, 12, 0);
const storage = new Map<string, string>();

beforeEach(() => {
  storage.clear();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value),
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Today desk task capture', () => {
  it('captures an explicit reminder with a relative day and time', () => {
    expect(parseTaskCommand('Remind me to call Sam tomorrow at 3pm', testDate)).toEqual({
      kind: 'capture',
      task: {
        title: 'call Sam',
        dueDate: '2026-12-31',
        dueTime: '15:00',
      },
    });
  });

  it('captures a task date after the task-list phrase and ignores sentence punctuation', () => {
    expect(parseTaskCommand('Add pick up groceries to my tasks tomorrow.', testDate)).toEqual({
      kind: 'capture',
      task: {
        title: 'pick up groceries',
        dueDate: '2026-12-31',
        dueTime: null,
      },
    });
  });

  it('resolves a weekday into the next matching local date', () => {
    expect(parseTaskCommand('Remind me to book a dentist Friday', testDate)).toEqual({
      kind: 'capture',
      task: {
        title: 'book a dentist',
        dueDate: '2027-01-01',
        dueTime: null,
      },
    });
  });

  it('does not infer a task from ordinary conversation', () => {
    expect(parseTaskCommand('I have a dentist appointment Friday', testDate)).toEqual({
      kind: 'not-task',
    });
  });

  it('asks for clarification instead of guessing unsupported relative dates', () => {
    expect(parseTaskCommand('Remind me to call Sam in two hours', testDate)).toMatchObject({
      kind: 'clarification',
      response: expect.stringContaining('I haven’t saved it.'),
    });
    expect(parseTaskCommand('Add pay bill in two weeks to my tasks', testDate)).toMatchObject({
      kind: 'clarification',
      response: expect.stringContaining('I haven’t saved it.'),
    });
    expect(parseTaskCommand('Add pay bill to my tasks next week', testDate)).toMatchObject({
      kind: 'clarification',
      response: expect.stringContaining('I haven’t saved it.'),
    });
  });

  it('asks when a reminder has no date instead of silently filing it', () => {
    expect(parseTaskCommand('Remind me to call Sam', testDate)).toMatchObject({
      kind: 'clarification',
      response: expect.stringContaining('When should I remind you'),
    });
  });

  it('persists, completes, and deletes captured tasks', () => {
    const task = createTodayTask({
      title: 'Call Sam',
      dueDate: '2026-12-31',
      dueTime: '15:00',
    });

    expect(loadTodayTasks()).toEqual([task]);
    expect(setTodayTaskCompleted(task.id, true)[0].completed).toBe(true);
    expect(deleteTodayTask(task.id)).toEqual([]);
  });
});
