import type { QueryClient, QueryKey } from "@tanstack/react-query";

/**
 * Shows a change before the server has confirmed it, and returns what was there before.
 *
 * Everything happens in one go: a switch that waits even for a moment flips back first. An
 * answer that is still on its way is thrown away, because it would undo the change.
 */
export function showAtOnce<Data>(
  client: QueryClient,
  queryKey: QueryKey,
  change: (data: Data) => Data,
): Data | undefined {
  void client.cancelQueries({ queryKey });
  const before = client.getQueryData<Data>(queryKey);
  if (before !== undefined) client.setQueryData<Data>(queryKey, change(before));
  return before;
}
