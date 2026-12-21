export async function fetchUnitEconomics(signal) {
  const response = await fetch('/api/unit-economics', {
    headers: { Accept: 'application/json' },
    signal,
  });

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error('The dashboard API returned an invalid JSON response.');
  }

  if (!response.ok) {
    throw new Error(payload?.error || 'The dashboard API request failed.');
  }
  if (!payload || !Array.isArray(payload.rows)) {
    throw new Error('The dashboard API returned an unexpected response.');
  }

  return payload.rows;
}
