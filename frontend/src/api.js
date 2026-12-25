async function call(path, options) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Can't reach the server. Check that the backend is running.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    const error = new Error(body?.error || "Can't reach the server. Check that the backend is running.");
    error.status = response.status;
    throw error;
  }
  return body;
}

export const get = (path, signal) => call(path, { signal });

export const post = (path, data = {}) =>
  call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
