import type { Track } from "@/audio/playback";
import { api, at } from "@/api/client";
import type { Segment } from "@/api/types";

/** One line as it will sound in the book. Changes to the line make it another sound. */
export function previewTrack(projectId: string, chapter: number, segment: Segment): Track {
  const { id, speaker, delivery } = segment;
  return {
    id: `line ${id} ${speaker} ${JSON.stringify(delivery)}`,
    source: () =>
      api.audio(at`/projects/${projectId}/script/${chapter}/segments/${id}/preview`, {}),
  };
}

/** A sample of a background sound. */
export function soundTrack(description: string, loop: boolean): Track {
  const query = new URLSearchParams({ description, loop: String(loop) });
  return {
    id: `sound ${description}`,
    source: () => api.audio(`/sounds/preview?${query.toString()}`),
  };
}
