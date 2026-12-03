function createUuidFromBytes(bytes: Uint8Array) {
  const versionByte = bytes[6]
  const variantByte = bytes[8]

  if (versionByte === undefined || variantByte === undefined) {
    throw new Error('Expected 16 random bytes to generate a UUID')
  }

  bytes[6] = (versionByte & 0x0f) | 0x40
  bytes[8] = (variantByte & 0x3f) | 0x80

  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0'))

  return [
    hex.slice(0, 4).join(''),
    hex.slice(4, 6).join(''),
    hex.slice(6, 8).join(''),
    hex.slice(8, 10).join(''),
    hex.slice(10, 16).join(''),
  ].join('-')
}

export function createId() {
  if (
    typeof globalThis.crypto !== 'undefined' &&
    typeof globalThis.crypto.randomUUID === 'function'
  ) {
    return globalThis.crypto.randomUUID()
  }

  if (
    typeof globalThis.crypto !== 'undefined' &&
    typeof globalThis.crypto.getRandomValues === 'function'
  ) {
    return createUuidFromBytes(
      globalThis.crypto.getRandomValues(new Uint8Array(16)),
    )
  }

  return `fallback-${Date.now()}-${Math.random().toString(16).slice(2)}`
}
