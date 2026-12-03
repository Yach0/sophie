import type { Module, ModulePath } from '@/lib/modules'
import { modules } from '@/lib/modules'

export function getActiveModule(pathname: string): Module | undefined {
  return modules.find((module) => pathname.startsWith(module.to))
}

export function isModulePath(value: string): value is ModulePath {
  return modules.some((module) => module.to === value)
}

export function getModuleNavigationTarget(
  values: Array<string>,
): ModulePath | null {
  const [value] = values
  return value && isModulePath(value) ? value : null
}
