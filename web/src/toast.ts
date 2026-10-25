// Error popups. Any module can raise one; the single <Toasts /> at the root shows them.
// The same message is never stacked twice, and at most four show at once.
export interface Toast { id: number; title: string; message: string }
type Listener = (toasts: Toast[]) => void

let toasts: Toast[] = []
let next = 1
const listeners = new Set<Listener>()
const emit = () => listeners.forEach((listener) => listener(toasts))

export function notifyError(title: string, message: string) {
  if (toasts.some((toast) => toast.title === title && toast.message === message)) return
  toasts = [...toasts, { id: next++, title, message }].slice(-4)
  emit()
}
export function dismissToast(id: number) {
  toasts = toasts.filter((toast) => toast.id !== id)
  emit()
}
export function clearToasts() {
  toasts = []
  emit()
}
export function subscribeToasts(listener: Listener) {
  listeners.add(listener)
  listener(toasts)
  return () => { listeners.delete(listener) }
}
