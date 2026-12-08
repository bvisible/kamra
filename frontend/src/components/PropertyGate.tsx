//// Neoffice — added file (no upstream equivalent)
// The desk mounts once the account's hotel is known (chooseProperty in lib/api.ts): its screens read the property
// as they mount.
import { useEffect, useState, type ReactNode } from "react"
import { chooseProperty, hasStoredProperty } from "../lib/api"

export default function PropertyGate({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(hasStoredProperty)
  useEffect(() => {
    if (!ready) chooseProperty().finally(() => setReady(true))
  }, [ready])
  return ready ? <>{children}</> : null
}
