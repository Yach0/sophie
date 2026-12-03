import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { getTMAEnvironment, outsideTelegram } from './environment'

const TMAContext = createContext(outsideTelegram)

export function TMAProvider({ children }: { children: ReactNode }) {
  const [environment, setEnvironment] = useState(outsideTelegram)

  useEffect(() => {
    let active = true
    void getTMAEnvironment().then((detected) => {
      if (active) setEnvironment(detected)
    })
    return () => {
      active = false
    }
  }, [])

  return (
    <TMAContext.Provider value={environment}>{children}</TMAContext.Provider>
  )
}

export function useTMA() {
  return useContext(TMAContext)
}
