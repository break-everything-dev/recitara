import type { Track } from "@/audio/playback";
import { api, at } from "@/api/client";
import type { AuditionRequest, Character } from "@/api/types";

/**
 * Lets a character speak: the given words, or a line of their own from the book.
 *
 * `onWords` learns which words it was.
 */
export function auditionTrack(
  projectId: string,
  character: Character,
  request: AuditionRequest = {},
  onWords?: (words: string) => void,
): Track {
  return {
    id: `audition ${character.id} ${JSON.stringify(request)}`,
    source: async () => {
      const path = at`/projects/${projectId}/cast/${character.id}/audition`;
      const response = await api.audio(path, request);
      onWords?.(decodeURIComponent(response.headers.get("X-Recitara-Text") ?? ""));
      return response;
    },
  };
}
