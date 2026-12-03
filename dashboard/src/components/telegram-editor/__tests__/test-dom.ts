import { JSDOM } from 'jsdom'

type GlobalWithDom = typeof globalThis & {
  window: Window
  document: Document
  Node: typeof Node
  navigator: Navigator
}

export function ensureDom() {
  if (typeof window !== 'undefined' && typeof document !== 'undefined') return

  const dom = new JSDOM('<!doctype html><html><body></body></html>')

  const win = dom.window as unknown as Window & typeof globalThis

  ;(globalThis as GlobalWithDom).window = win
  ;(globalThis as GlobalWithDom).document = win.document
  ;(globalThis as GlobalWithDom).Node = win.Node

  if (typeof (globalThis as GlobalWithDom).navigator === 'undefined') {
    ;(globalThis as GlobalWithDom).navigator = win.navigator
  }
}
