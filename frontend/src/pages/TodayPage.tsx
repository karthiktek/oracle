import { useEffect, useState } from 'react';
import { ArrowRight, CalendarDays, Check, Circle, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import {
  deleteTodayTask,
  formatTaskSchedule,
  loadTodayTasks,
  setTodayTaskCompleted,
  type TodayTask,
} from '../lib/today';

function TaskList({
  title,
  tasks,
  onToggle,
  onDelete,
}: {
  title: string;
  tasks: TodayTask[];
  onToggle: (task: TodayTask) => void;
  onDelete: (task: TodayTask) => void;
}) {
  if (tasks.length === 0) return null;
  return (
    <section className="mb-6">
      <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
        {title} <span className="ml-1">{tasks.length}</span>
      </h2>
      <div className="flex flex-col gap-2">
        {tasks.map((task) => (
          <article
            key={task.id}
            className="flex items-center gap-3 rounded-xl px-4 py-3"
            style={{
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
            }}
          >
            <button
              type="button"
              onClick={() => onToggle(task)}
              aria-label={task.completed ? `Reopen ${task.title}` : `Complete ${task.title}`}
              className="shrink-0 cursor-pointer"
              style={{ color: task.completed ? 'var(--color-accent)' : 'var(--color-text-tertiary)' }}
            >
              {task.completed ? <Check size={18} /> : <Circle size={18} />}
            </button>
            <div className="min-w-0 flex-1">
              <p
                className="truncate text-sm"
                style={{
                  color: task.completed ? 'var(--color-text-tertiary)' : 'var(--color-text)',
                  textDecoration: task.completed ? 'line-through' : 'none',
                }}
              >
                {task.title}
              </p>
              <p className="mt-1 text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                {formatTaskSchedule(task)}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onDelete(task)}
              aria-label={`Delete ${task.title}`}
              className="shrink-0 rounded-md p-1.5 cursor-pointer"
              style={{ color: 'var(--color-text-tertiary)' }}
            >
              <Trash2 size={15} />
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}

export function TodayPage() {
  const navigate = useNavigate();
  const [tasks, setTasks] = useState<TodayTask[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const today = new Date();
  const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  const dateLabel = today.toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  });

  useEffect(() => {
    try {
      setTasks(loadTodayTasks());
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Could not load Today desk items.';
      setLoadError(message);
      toast.error(message);
    } finally {
      setLoaded(true);
    }
  }, []);

  const changeCompletion = (task: TodayTask) => {
    try {
      setTasks(setTodayTaskCompleted(task.id, !task.completed));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Could not update this item.');
    }
  };

  const removeTask = (task: TodayTask) => {
    try {
      setTasks(deleteTodayTask(task.id));
      toast.success('Removed from your Today desk.');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Could not remove this item.');
    }
  };

  const active = tasks.filter((task) => !task.completed);
  const completed = tasks.filter((task) => task.completed);
  const sortBySchedule = (left: TodayTask, right: TodayTask) =>
    (left.dueDate ?? '').localeCompare(right.dueDate ?? '')
      || (left.dueTime ?? '').localeCompare(right.dueTime ?? '');

  return (
    <div className="flex-1 overflow-y-auto px-6 py-10">
      <div className="mx-auto max-w-3xl">
        <header className="mb-8">
          <div className="mb-2 flex items-center gap-2">
            <CalendarDays size={18} style={{ color: 'var(--color-accent)' }} />
            <span className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--color-accent)' }}>
              {dateLabel}
            </span>
          </div>
          <h1 className="text-2xl font-semibold" style={{ color: 'var(--color-text)' }}>
            Today desk
          </h1>
          <p className="mt-2 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            Tell Oracle “Remind me to call Sam tomorrow” or “Add pick up groceries to my tasks.”
          </p>
        </header>

        {!loaded ? (
          <p className="text-sm" style={{ color: 'var(--color-text-tertiary)' }}>Loading your list…</p>
        ) : loadError ? (
          <p className="text-sm" role="alert" style={{ color: 'var(--color-error)' }}>{loadError}</p>
        ) : tasks.length === 0 ? (
          <div
            className="rounded-2xl p-6"
            style={{ background: 'var(--color-bg-secondary)', border: '1px solid var(--color-border)' }}
          >
            <h2 className="text-sm font-medium" style={{ color: 'var(--color-text)' }}>
              Your list is clear
            </h2>
            <p className="mt-2 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              Say a clear request such as “Remind me to call Sam Friday.” Oracle will save it here and confirm what it heard.
            </p>
            <button
              type="button"
              onClick={() => navigate('/')}
              className="mt-4 inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm cursor-pointer"
              style={{ background: 'var(--color-accent)', color: 'var(--color-on-accent)' }}
            >
              Talk to Oracle <ArrowRight size={15} />
            </button>
          </div>
        ) : (
          <>
            <TaskList
              title="Overdue"
              tasks={active.filter((task) => task.dueDate && task.dueDate < todayKey).sort(sortBySchedule)}
              onToggle={changeCompletion}
              onDelete={removeTask}
            />
            <TaskList
              title="Today"
              tasks={active.filter((task) => task.dueDate === todayKey).sort(sortBySchedule)}
              onToggle={changeCompletion}
              onDelete={removeTask}
            />
            <TaskList
              title="Upcoming"
              tasks={active.filter((task) => task.dueDate && task.dueDate > todayKey).sort((a, b) =>
                sortBySchedule(a, b),
              )}
              onToggle={changeCompletion}
              onDelete={removeTask}
            />
            <TaskList
              title="No date"
              tasks={active.filter((task) => !task.dueDate)}
              onToggle={changeCompletion}
              onDelete={removeTask}
            />
            <TaskList
              title="Completed"
              tasks={completed}
              onToggle={changeCompletion}
              onDelete={removeTask}
            />
            {active.length === 0 && (
              <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                You’re all caught up. Tell Oracle whenever something new comes up.
              </p>
            )}
          </>
        )}
        <p className="mt-8 text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
          Saved on this device. Calendar sync and timed notifications are not enabled yet.
        </p>
      </div>
    </div>
  );
}
