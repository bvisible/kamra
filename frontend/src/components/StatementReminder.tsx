//// Neoffice — added file (no upstream equivalent): what a hotel of Switzerland owes by law and is due, said on Today to whoever keeps it.
// The hotel app answers (`neohotel.hesta_page.today_lines`): the statement of the month for the federal statistics that is to hand in, or
// whose e-mail did not leave, of the hotel shown, for whoever may read it (the front desk gets nothing); a site without that app draws
// nothing. One line each, amber while there is time and red once it is late or something blocks it, that opens the page of the month.
import { useEffect, useState } from "react"
import { AlertTriangle, CalendarClock, ChevronRight } from "lucide-react"
import { call, getCurrentProperty } from "../lib/api"
import { onFrameShownAgain, openInDesk } from "../lib/framed"
import { cn } from "../lib/utils"

type Line = { label: string; tone: "amber" | "red"; route: string }

const TONES = {
  amber: "border-amber-200 bg-amber-50 text-amber-800 hover:border-amber-300",
  red: "border-rose-200 bg-rose-50 text-rose-800 hover:border-rose-300",
}

/** `stamp`: changes with each reading of the day, and the lines are read again with it. They are also read again when the desk shows the
 *  frame again: coming back from the page of the month just handed in, the line must be gone at once. */
export function StatementReminder({ stamp }: { stamp: unknown }) {
  const [lines, setLines] = useState<Line[]>([])
  const [returns, setReturns] = useState(0)

  useEffect(() => onFrameShownAgain(() => setReturns((n) => n + 1)), [])

  useEffect(() => {
    let current = true
    call<Line[]>("neohotel.hesta_page.today_lines", { property: getCurrentProperty() })
      .then((rows) => current && setLines(Array.isArray(rows) ? rows : []))
      .catch(() => current && setLines([]))
    return () => {
      current = false
    }
  }, [stamp, returns])

  if (!lines.length) return null
  return (
    <ul className="mb-4 space-y-2">
      {lines.map((line) => {
        const Icon = line.tone === "red" ? AlertTriangle : CalendarClock
        return (
          <li key={`${line.route} ${line.label}`}>
            <a
              href={line.route}
              target="_top"
              onClick={(event) => openInDesk(event, line.route)}
              className={cn("flex min-h-11 items-center gap-3 rounded-lg border px-4 py-2.5 text-sm font-medium transition-colors", TONES[line.tone] ?? TONES.amber)}
            >
              <Icon className="size-4 shrink-0" aria-hidden />
              <span className="min-w-0 flex-1">{line.label}</span>
              <ChevronRight className="size-4 shrink-0" aria-hidden />
            </a>
          </li>
        )
      })}
    </ul>
  )
}
