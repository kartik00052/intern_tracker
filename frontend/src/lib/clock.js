let provider = () => Date.now();

export function setNowProvider(nextProvider) {
  provider = typeof nextProvider === 'function' ? nextProvider : () => Date.now();
}

export function now() {
  return provider();
}
