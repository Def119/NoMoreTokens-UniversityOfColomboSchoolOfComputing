import { useMemo, useState } from "react";
import type { BookingSpec, PublicCalendarSlot } from "./api";
import { IconChevronLeft, IconChevronRight } from "./Icons";

export type CalendarBookingItem = BookingSpec | PublicCalendarSlot;

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

export function toIsoDateLocal(d: Date): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

export function addDaysIso(isoDate: string, deltaDays: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  return `${dt.getUTCFullYear()}-${pad2(dt.getUTCMonth() + 1)}-${pad2(dt.getUTCDate())}`;
}

function monthTitle(year: number, monthIndex: number): string {
  return new Date(Date.UTC(year, monthIndex, 1)).toLocaleString("en-US", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

function daysInMonth(year: number, monthIndex: number): number {
  return new Date(Date.UTC(year, monthIndex + 1, 0)).getUTCDate();
}

function mondayFirstWeekday(year: number, monthIndex: number, day: number): number {
  const sun0 = new Date(Date.UTC(year, monthIndex, day)).getUTCDay();
  return (sun0 + 6) % 7;
}

function isBookingItem(item: CalendarBookingItem): item is BookingSpec {
  return "booking_id" in item && "notes" in item;
}

function bookingKind(item: CalendarBookingItem): "booked" | "blocked" {
  return item.status === "blocked" ? "blocked" : "booked";
}

function bookingLabel(item: CalendarBookingItem): string {
  if ("label" in item && item.label) return item.label;
  if (item.status === "blocked") return "Studio blocked";
  if (item.status === "in_progress") return "In progress";
  return "Booked project";
}

export function BookingCalendar({
  bookings,
  mode,
  onClickOpenDay,
  onSelectBooking,
}: {
  bookings: CalendarBookingItem[];
  mode: "buyer" | "maker";
  onClickOpenDay?: (isoDate: string) => void;
  onSelectBooking?: (booking: CalendarBookingItem) => void;
}) {
  const todayIso = useMemo(() => toIsoDateLocal(new Date()), []);
  const [todayYear, todayMonth] = useMemo(() => {
    const [y, m] = todayIso.split("-").map(Number);
    return [y, m - 1];
  }, [todayIso]);

  const [viewYear, setViewYear] = useState(todayYear);
  const [viewMonth, setViewMonth] = useState(todayMonth);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);

  const activeBookings = useMemo(
    () =>
      bookings.filter(
        (b) =>
          b.status === "accepted" ||
          b.status === "in_progress" ||
          b.status === "blocked",
      ),
    [bookings],
  );

  const cells = useMemo(() => {
    const firstOffset = mondayFirstWeekday(viewYear, viewMonth, 1);
    const totalDays = daysInMonth(viewYear, viewMonth);
    const prevYear = viewMonth === 0 ? viewYear - 1 : viewYear;
    const prevMonth = viewMonth === 0 ? 11 : viewMonth - 1;
    const prevMonthDays = daysInMonth(prevYear, prevMonth);

    const grid: Array<{ iso: string; day: number; inMonth: boolean }> = [];
    for (let i = firstOffset - 1; i >= 0; i -= 1) {
      const day = prevMonthDays - i;
      grid.push({
        iso: `${prevYear}-${pad2(prevMonth + 1)}-${pad2(day)}`,
        day,
        inMonth: false,
      });
    }
    for (let day = 1; day <= totalDays; day += 1) {
      grid.push({
        iso: `${viewYear}-${pad2(viewMonth + 1)}-${pad2(day)}`,
        day,
        inMonth: true,
      });
    }
    const nextYear = viewMonth === 11 ? viewYear + 1 : viewYear;
    const nextMonth = viewMonth === 11 ? 0 : viewMonth + 1;
    let nextDay = 1;
    while (grid.length % 7 !== 0) {
      grid.push({
        iso: `${nextYear}-${pad2(nextMonth + 1)}-${pad2(nextDay)}`,
        day: nextDay,
        inMonth: false,
      });
      nextDay += 1;
    }
    return grid;
  }, [viewYear, viewMonth]);

  const monthStartIso = `${viewYear}-${pad2(viewMonth + 1)}-01`;
  const monthEndIso = `${viewYear}-${pad2(viewMonth + 1)}-${pad2(
    daysInMonth(viewYear, viewMonth),
  )}`;

  const monthStats = useMemo(() => {
    let bookedDays = 0;
    let blockedDays = 0;
    for (const cell of cells) {
      if (!cell.inMonth) continue;
      const dayMatches = activeBookings.filter(
        (b) => cell.iso >= b.start_date && cell.iso <= b.end_date,
      );
      if (dayMatches.some((b) => bookingKind(b) === "booked")) bookedDays += 1;
      else if (dayMatches.some((b) => bookingKind(b) === "blocked")) blockedDays += 1;
    }
    return {
      bookedDays,
      blockedDays,
      openDays: daysInMonth(viewYear, viewMonth) - bookedDays - blockedDays,
    };
  }, [cells, activeBookings, viewYear, viewMonth]);

  const selectedDayItems = useMemo(() => {
    if (!selectedDay) return [];
    return activeBookings.filter(
      (b) => selectedDay >= b.start_date && selectedDay <= b.end_date,
    );
  }, [selectedDay, activeBookings]);

  const shiftMonth = (delta: number) => {
    const dt = new Date(Date.UTC(viewYear, viewMonth + delta, 1));
    setViewYear(dt.getUTCFullYear());
    setViewMonth(dt.getUTCMonth());
  };

  return (
    <div className="calendar-shell" aria-label="Workshop availability calendar">
      <div className="calendar-toolbar">
        <div>
          <h3>{monthTitle(viewYear, viewMonth)}</h3>
          <p className="calendar-meta">
            {monthStats.openDays} open · {monthStats.bookedDays} booked ·{" "}
            {monthStats.blockedDays} blocked
          </p>
        </div>
        <div className="actions-row">
          <button
            type="button"
            onClick={() => shiftMonth(-1)}
            aria-label="Previous month"
          >
            <IconChevronLeft />
            Prev
          </button>
          <button
            type="button"
            onClick={() => {
              setViewYear(todayYear);
              setViewMonth(todayMonth);
            }}
          >
            Today
          </button>
          <button
            type="button"
            onClick={() => shiftMonth(1)}
            aria-label="Next month"
          >
            Next
            <IconChevronRight />
          </button>
        </div>
      </div>

      <div className="calendar-legend" aria-label="Calendar legend">
        <span>
          <i className="legend-dot legend-open" aria-hidden="true" /> Open
        </span>
        <span>
          <i className="legend-dot legend-booked" aria-hidden="true" /> Booked project
        </span>
        <span>
          <i className="legend-dot legend-blocked" aria-hidden="true" /> Studio blocked
        </span>
        <span>
          <i className="legend-dot legend-today" aria-hidden="true" /> Today
        </span>
      </div>

      <div className="calendar-grid" role="grid" aria-label={monthTitle(viewYear, viewMonth)}>
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((wd) => (
          <div key={wd} className="calendar-weekday" role="columnheader">
            {wd}
          </div>
        ))}
        {cells.map((cell) => {
          const matches = activeBookings.filter(
            (b) => cell.iso >= b.start_date && cell.iso <= b.end_date,
          );
          const hasBooked = matches.some((b) => bookingKind(b) === "booked");
          const hasBlocked = matches.some((b) => bookingKind(b) === "blocked");
          const isToday = cell.iso === todayIso;
          const isSelected = cell.iso === selectedDay;

          const classes = [
            "calendar-day",
            !cell.inMonth ? "is-outside" : "",
            hasBooked ? "is-booked" : hasBlocked ? "is-blocked" : "is-open",
            isToday ? "is-today" : "",
            isSelected ? "is-selected" : "",
          ]
            .filter(Boolean)
            .join(" ");

          const summaryTitle = matches.length
            ? `${cell.iso}: ${matches.map(bookingLabel).join(", ")}`
            : `${cell.iso}: Open`;

          return (
            <button
              key={cell.iso}
              type="button"
              className={classes}
              title={summaryTitle}
              aria-label={summaryTitle}
              onClick={() => {
                setSelectedDay(cell.iso);
                if (matches.length > 0 && onSelectBooking) {
                  onSelectBooking(matches[0]);
                } else if (matches.length === 0 && mode === "maker" && onClickOpenDay) {
                  onClickOpenDay(cell.iso);
                }
              }}
            >
              <span className="calendar-day-num">{cell.day}</span>
              {matches.length > 0 && (
                <span className="calendar-day-tag">
                  {hasBooked ? "Booked" : "Blocked"}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {selectedDay && (
        <div className="calendar-day-detail">
          <div className="candidate-top">
            <strong className="mono">{selectedDay}</strong>
            {mode === "maker" && selectedDayItems.length === 0 && onClickOpenDay && (
              <button type="button" onClick={() => onClickOpenDay(selectedDay)}>
                Block this date
              </button>
            )}
          </div>
          {selectedDayItems.length === 0 ? (
            <p className="muted-text">
              Open workshop capacity on {selectedDay}.
              {mode === "maker" ? " Click 'Block this date' to mark time off." : ""}
            </p>
          ) : (
            <ul className="compact-list">
              {selectedDayItems.map((item) => (
                <li key={item.booking_id}>
                  <b>{bookingLabel(item)}</b>{" "}
                  <span className="mono">
                    ({item.start_date} → {item.end_date})
                  </span>
                  {item.reserved_units > 0 ? ` · ${item.reserved_units} units` : ""}
                  {mode === "maker" && isBookingItem(item) && item.notes
                    ? ` — ${item.notes}`
                    : ""}
                  {mode === "maker" && onSelectBooking && (
                    <>
                      {" "}
                      <button
                        type="button"
                        className="link-btn"
                        onClick={() => onSelectBooking(item)}
                      >
                        Manage
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {!activeBookings.some(
        (b) => b.end_date >= monthStartIso && b.start_date <= monthEndIso,
      ) && (
        <p className="muted-text" style={{ marginTop: 4 }}>
          No scheduled bookings or blocked spans in {monthTitle(viewYear, viewMonth)}.
        </p>
      )}
    </div>
  );
}
