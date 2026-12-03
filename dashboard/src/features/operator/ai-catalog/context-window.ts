import type { QueryClient } from '@tanstack/react-query'
import { openRouterModels, providerModels } from './catalog-data'
import type { UpstreamModel } from './catalog-forms'

function lookupOpenAIContext(modelId: string): number | null {
  if (!modelId) return null
  const name = modelId
    .toLowerCase()
    .trim()
    .replace(/^(?:[a-z0-9_.-]+\/)+/i, '')

  if (/^o3(?:-|$)/.test(name)) return 200_000
  if (/^o1-(?:mini|preview)(?:-|$)/.test(name)) return 128_000
  if (/^o1(?:-|$)/.test(name)) return 200_000
  if (/^chatgpt-4o(?:-|$)/.test(name)) return 128_000
  if (/^gpt-4o(?:-|$)/.test(name)) return 128_000
  if (/^gpt-4\.5(?:-|$)/.test(name)) return 128_000
  if (/^gpt-4-turbo(?:-|$)/.test(name)) return 128_000
  if (/^gpt-4-(?:0125|1106)(?:-|$)/.test(name)) return 128_000
  if (/^gpt-4-32k(?:-|$)/.test(name)) return 32_768
  if (/^gpt-4(?:-|$)/.test(name)) return 8_192
  if (/^gpt-3\.5-turbo-16k(?:-|$)/.test(name)) return 16_385
  if (/^gpt-3\.5-turbo-(?:0125|1106)(?:-|$)/.test(name)) return 16_385
  if (/^gpt-3\.5-turbo-instruct(?:-|$)/.test(name)) return 4_096
  if (/^gpt-3\.5-turbo-(?:0613|0301)(?:-|$)/.test(name)) return 4_096
  if (/^gpt-3\.5-turbo(?:-|$)/.test(name)) return 16_385
  if (/^gpt-3\.5(?:-|$)/.test(name)) return 4_096
  if (/^gpt-5(?:\.|$|-)/.test(name)) return 400_000
  if (/^gpt-6(?:\.|$|-)/.test(name)) return 1_050_000

  return null
}

export function modelContext(model: UpstreamModel) {
  return model.context_length && model.context_length > 0
    ? model.context_length
    : lookupOpenAIContext(model.id)
}

function findContext(models: Array<UpstreamModel>, modelId: string) {
  const name = modelId.toLowerCase()
  const exact = models.find(
    (model) =>
      model.id.toLowerCase() === name && (model.context_length ?? 0) > 0,
  )
  const shortName = name.split('/').at(-1)
  const matches = models.filter(
    (model) =>
      (model.context_length ?? 0) > 0 &&
      (model.id.toLowerCase().split('/').at(-1) === shortName ||
        model.name.toLowerCase() === name),
  )
  const match = exact ?? (matches.length === 1 ? matches[0] : undefined)
  return match?.context_length
    ? { tokens: match.context_length, id: match.id }
    : undefined
}

export async function detectContext(
  queryClient: QueryClient,
  provider: string,
  modelId: string,
) {
  const sources = [
    {
      load: () =>
        queryClient.fetchQuery({
          ...providerModels(provider),
          staleTime: 300_000,
        }),
      source: provider,
    },
    {
      load: () =>
        queryClient.fetchQuery({ ...openRouterModels, staleTime: 300_000 }),
      source: 'OpenRouter',
    },
  ]
  for (const { source, load } of sources) {
    try {
      const models = await load()
      const match = findContext(models, modelId)
      if (match) return { ...match, source }
    } catch {
      // A provider can omit its models endpoint. The next source can still resolve the ID.
    }
  }
  const tokens = lookupOpenAIContext(modelId)
  return tokens ? { tokens, id: modelId, source: 'OpenAI' } : undefined
}
