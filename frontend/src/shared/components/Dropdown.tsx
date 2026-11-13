// A small popover menu, as in the Gemini and Claude composers: a trigger, and a
// list of options that opens above or below it. Escape or a click elsewhere
// closes it; arrow keys move between options; choosing one closes it.
import { Check } from 'lucide-react';
import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

export interface DropdownOption<T extends string> {
  value: T;
  label: string;
  description?: string;
  icon?: ReactNode;
}

interface DropdownProps<T extends string> {
  label: string;
  trigger: (open: boolean) => ReactNode;
  options: readonly DropdownOption<T>[];
  selected?: T | null;
  onChoose: (value: T) => void;
  placement?: 'above' | 'below';
  align?: 'start' | 'end';
  heading?: string;
  triggerClassName?: string;
  /** A small menu of short actions (a chat's Pin, Rename, Delete). */
  compact?: boolean;
}

export function Dropdown<T extends string>({
  label,
  trigger,
  options,
  selected = null,
  onChoose,
  placement = 'above',
  align = 'start',
  heading,
  triggerClassName = '',
  compact = false,
}: DropdownProps<T>) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const items = useRef<(HTMLButtonElement | null)[]>([]);
  const menuId = useId();

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const onClick = (event: MouseEvent) => {
      if (root.current !== null && !root.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onClick);
    const current = options.findIndex((option) => option.value === selected);
    items.current[Math.max(0, current)]?.focus();
    return () => {
      document.removeEventListener('mousedown', onClick);
    };
  }, [open, options, selected]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      setOpen(false);
      return;
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') {
      return;
    }
    event.preventDefault();
    const index = items.current.findIndex((item) => item === document.activeElement);
    const step = event.key === 'ArrowDown' ? 1 : -1;
    items.current[(index + step + options.length) % options.length]?.focus();
  };

  return (
    <div ref={root} className="relative" onKeyDown={onKeyDown}>
      <button
        type="button"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen((value) => !value);
        }}
        className={triggerClassName}
      >
        {trigger(open)}
      </button>
      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={label}
          className={`animate-rise border-line bg-solid shadow-float absolute z-50 border ${
            compact ? 'w-40 rounded-xl p-1' : 'w-72 rounded-2xl p-1.5'
          } ${
            placement === 'above' ? 'bottom-full mb-2' : 'top-full mt-2'
          } ${align === 'start' ? 'left-0' : 'right-0'}`}
        >
          {heading !== undefined && (
            <p className="text-faint px-3 pt-1.5 pb-1 text-xs font-medium">{heading}</p>
          )}
          {options.map((option, index) => (
            <button
              key={option.value}
              ref={(element) => {
                items.current[index] = element;
              }}
              type="button"
              role="menuitemradio"
              aria-checked={option.value === selected}
              onClick={() => {
                onChoose(option.value);
                setOpen(false);
              }}
              className={`hover:bg-raised focus:bg-raised flex w-full text-left outline-none transition-colors ${
                compact
                  ? 'items-center gap-2 rounded-lg px-2.5 py-1.5'
                  : 'items-start gap-3 rounded-xl px-3 py-2'
              }`}
            >
              {option.icon !== undefined && (
                <span className={`text-muted shrink-0 ${compact ? '' : 'mt-0.5'}`}>
                  {option.icon}
                </span>
              )}
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-medium">{option.label}</span>
                {option.description !== undefined && (
                  <span className="text-muted block text-xs">{option.description}</span>
                )}
              </span>
              {option.value === selected && (
                <Check size={16} aria-hidden className="text-accent mt-0.5 shrink-0" />
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
