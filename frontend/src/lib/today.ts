export interface TodayTask {
  id: string;
  title: string;
  dueDate: string | null;
  dueTime: string | null;
  createdAt: number;
  completed: boolean;
}

export interface TaskCapture {
  title: string;
  dueDate: string | null;
  dueTime: string | null;
}

export type TaskCommand =
  | { kind: 'capture'; task: TaskCapture }
  | { kind: 'clarification'; response: string }
  | { kind: 'not-task' };

const STORAGE_KEY = 'openjarvis-today-tasks';
const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
const UNSUPPORTED_SCHEDULE =
  /\b(?:in\s+(?:a|an|\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:minutes?|hours?|days?|weeks?|months?)|later today|next (?:week|month))\b/i;

function localDateString(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function isValidDate(value: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return false;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return localDateString(date) === value;
}

function isTodayTask(value: unknown): value is TodayTask {
  if (!value || typeof value !== 'object') return false;
  const task = value as Record<string, unknown>;
  return typeof task.id === 'string'
    && typeof task.title === 'string'
    && task.title.trim().length > 0
    && (task.dueDate === null || (typeof task.dueDate === 'string' && isValidDate(task.dueDate)))
    && (task.dueTime === null || (typeof task.dueTime === 'string' && /^\d{2}:\d{2}$/.test(task.dueTime)))
    && typeof task.createdAt === 'number'
    && Number.isFinite(task.createdAt)
    && typeof task.completed === 'boolean';
}

export function loadTodayTasks(): TodayTask[] {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) return [];

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error('Saved Today desk items could not be read.');
  }
  if (!Array.isArray(parsed) || !parsed.every(isTodayTask)) {
    throw new Error('Saved Today desk items have an invalid format.');
  }
  return parsed;
}

function saveTodayTasks(tasks: TodayTask[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
}

export function createTodayTask(capture: TaskCapture): TodayTask {
  const task: TodayTask = {
    id: globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
    title: capture.title,
    dueDate: capture.dueDate,
    dueTime: capture.dueTime,
    createdAt: Date.now(),
    completed: false,
  };
  saveTodayTasks([task, ...loadTodayTasks()]);
  return task;
}

export function setTodayTaskCompleted(id: string, completed: boolean): TodayTask[] {
  const tasks = loadTodayTasks();
  if (!tasks.some((task) => task.id === id)) {
    throw new Error('That Today desk item no longer exists.');
  }
  const updated = tasks.map((task) => task.id === id ? { ...task, completed } : task);
  saveTodayTasks(updated);
  return updated;
}

export function deleteTodayTask(id: string): TodayTask[] {
  const tasks = loadTodayTasks();
  if (!tasks.some((task) => task.id === id)) {
    throw new Error('That Today desk item no longer exists.');
  }
  const updated = tasks.filter((task) => task.id !== id);
  saveTodayTasks(updated);
  return updated;
}

function parseTime(value: string): string | null {
  const match = /^(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?$/i.exec(value.trim());
  if (!match) return null;
  let hour = Number(match[1]);
  const minute = Number(match[2] ?? '0');
  const meridiem = match[3]?.toLowerCase().replace(/\./g, '');
  if (minute > 59 || hour > (meridiem ? 12 : 23) || (meridiem && hour === 0)) return null;
  if (meridiem === 'pm' && hour < 12) hour += 12;
  if (meridiem === 'am' && hour === 12) hour = 0;
  return `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
}

function parseDate(value: string, now: Date): string | null {
  if (isValidDate(value)) return value;
  const date = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const lower = value.toLowerCase();
  if (lower === 'today') return localDateString(date);
  if (lower === 'tomorrow') {
    date.setDate(date.getDate() + 1);
    return localDateString(date);
  }
  if (lower === 'day after tomorrow') {
    date.setDate(date.getDate() + 2);
    return localDateString(date);
  }

  const weekdayMatch = /^(?:(this|next)\s+)?(sunday|monday|tuesday|wednesday|thursday|friday|saturday)$/.exec(lower);
  if (!weekdayMatch) return null;
  const [, qualifier, weekday] = weekdayMatch;
  let daysAhead = (WEEKDAYS.indexOf(weekday) - date.getDay() + 7) % 7;
  if (qualifier === 'next') daysAhead = daysAhead === 0 ? 7 : daysAhead + 7;
  date.setDate(date.getDate() + daysAhead);
  return localDateString(date);
}

function extractSchedule(text: string, now: Date): TaskCapture {
  let remaining = text.trim();
  let dueDate: string | null = null;
  let dueTime: string | null = null;

  for (let attempt = 0; attempt < 2; attempt += 1) {
    if (dueTime === null) {
      const time = /\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?)\s*$/i.exec(remaining);
      if (time) {
        dueTime = parseTime(time[1]);
        if (dueTime) remaining = remaining.slice(0, time.index).trim();
      }
    }
    if (dueDate === null) {
      const date = /\s+(?:on\s+)?(day after tomorrow|tomorrow|today|(?:(?:this|next)\s+)?(?:sunday|monday|tuesday|wednesday|thursday|friday|saturday)|\d{4}-\d{2}-\d{2})\s*$/i.exec(remaining);
      if (date) {
        dueDate = parseDate(date[1], now);
        if (dueDate) remaining = remaining.slice(0, date.index).trim();
      }
    }
  }

  if (dueTime && !dueDate) dueDate = localDateString(now);
  return {
    title: remaining.replace(/[.,;:!?]+$/, '').trim(),
    dueDate,
    dueTime,
  };
}

export function parseTaskCommand(input: string, now = new Date()): TaskCommand {
  const text = input.trim().replace(/[.!?]+$/, '').trim();
  const unsupportedSchedule = UNSUPPORTED_SCHEDULE.exec(text);
  const unsupportedAtEnd = unsupportedSchedule !== null
    && unsupportedSchedule.index + unsupportedSchedule[0].length === text.length;
  const commandText = unsupportedAtEnd
    ? text.slice(0, unsupportedSchedule.index).trim()
    : text;
  const schedule = extractSchedule(commandText, now);
  const patterns: Array<{ pattern: RegExp; reminder?: boolean }> = [
    { pattern: /^remind me to\s+(.+)$/i, reminder: true },
    { pattern: /^add\s+(.+?)\s+to\s+(?:my\s+)?(?:tasks?|to[- ]?do(?:\s+list)?|list)$/i },
    { pattern: /^(?:add|create|make)\s+(?:a\s+)?task\s*(?::|to)\s*(.+)$/i },
    { pattern: /^note(?: this)?(?: down)?\s*[:,]?\s*(.+)$/i },
    { pattern: /^write this down\s*[:,]?\s*(.+)$/i },
  ];
  const matched = patterns
    .map(({ pattern, reminder }) => ({ match: pattern.exec(schedule.title), reminder }))
    .find(({ match }) => match !== null);
  if (!matched?.match) return { kind: 'not-task' };

  if (unsupportedSchedule || UNSUPPORTED_SCHEDULE.test(matched.match[1])) {
    return {
      kind: 'clarification',
      response: 'I heard that you want a reminder, but I can’t reliably schedule that time yet. Try “tomorrow”, a weekday, or a date like 2027-01-05. I haven’t saved it.',
    };
  }

  const task = extractSchedule(matched.match[1], now);
  task.dueDate ??= schedule.dueDate;
  task.dueTime ??= schedule.dueTime;
  if (!task.title) {
    return {
      kind: 'clarification',
      response: 'What should I add to your Today desk? I haven’t saved anything yet.',
    };
  }
  if (matched.reminder && !task.dueDate) {
    return {
      kind: 'clarification',
      response: `When should I remind you to ${task.title}? Say “today”, “tomorrow”, a weekday, or a date like 2027-01-05. I haven’t saved it yet.`,
    };
  }
  return { kind: 'capture', task };
}

export function formatTaskSchedule(task: Pick<TodayTask, 'dueDate' | 'dueTime'>, now = new Date()): string {
  let dateLabel = '';
  if (task.dueDate) {
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const due = new Date(`${task.dueDate}T00:00:00`);
    const difference = Math.round((due.getTime() - today.getTime()) / 86400000);
    dateLabel = difference === 0
      ? 'Today'
      : difference === 1
        ? 'Tomorrow'
        : due.toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' });
  }
  const timeLabel = task.dueTime
    ? new Date(`2000-01-01T${task.dueTime}:00`).toLocaleTimeString(undefined, {
      hour: 'numeric',
      minute: '2-digit',
    })
    : '';
  return [dateLabel, timeLabel].filter(Boolean).join(' · ') || 'No date';
}
