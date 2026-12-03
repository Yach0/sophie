import { useRouterState } from '@tanstack/react-router'

export function useActiveNoteId() {
  return useRouterState({
    select: (state) => {
      for (let index = state.matches.length - 1; index >= 0; index -= 1) {
        const match = state.matches[index]
        if (match?.routeId === '/notes/$noteId') {
          return match.params.noteId
        }
      }

      return null
    },
  })
}

export function useActiveModerationModuleId() {
  return useRouterState({
    select: (state) => {
      for (let index = state.matches.length - 1; index >= 0; index -= 1) {
        const match = state.matches[index]
        if (match?.routeId === '/moderation/$moduleId') {
          return match.params.moduleId
        }
      }

      return null
    },
  })
}
