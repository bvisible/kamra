//// Neoffice — added file (no upstream equivalent)
// The desk mounts once the account's hotel is known (pickOwnProperty in lib/api.ts): its screens read the property
// as they mount, and upstream starts them on its demonstration hotel, which no Neoffice site has.
import { useEffect, useState, type ReactNode } from "react"
import { hasStoredProperty, pickOwnProperty } from "../lib/api"

export default function PropertyGate({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(hasStoredProperty)
  useEffect(() => {
    if (!ready) pickOwnProperty().catch(() => undefined).finally(() => setReady(true))
  }, [ready])
  return ready ? <>{children}</> : null
}
