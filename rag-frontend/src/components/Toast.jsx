import { useEffect } from 'react'
import { CheckCircle, WarningCircle, Info } from '@phosphor-icons/react'


export default function Toast({ toast, onDismiss }) {
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(onDismiss, 4000)
    return () => clearTimeout(timer) // cancel the old timer if a new toast replaces this one
  }, [toast, onDismiss])

  if (!toast) return null

  const icons = {
    success: <CheckCircle size={18} weight="fill" />,
    error: <WarningCircle size={18} weight="fill" />,
    info: <Info size={18} weight="fill" />,
  }

  return (
    <div className="toast-stack">
      <div className={`toast toast-${toast.type}`} role="alert">
        {icons[toast.type]}
        {toast.message}
      </div>
    </div>
  )
}
