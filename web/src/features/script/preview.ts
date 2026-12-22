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

/** "Found: Rain on glass, by A. Recordist, CC0", from the headers of a sample. */
function describeFind({ headers }: Response): string {
  const read = (name: string) => decodeURIComponent(headers.get(`X-Sound-${name}`) ?? "");
  const title = read("Title");
  if (!title) return "";
  if (read("Synthetic") === "true") return `${title}, made by Recitara itself.`;
  return `${[title, read("Author") && `by ${read("Author")}`, read("Licence")].filter(Boolean).join(", ")}.`;
}

/** A sample of a background sound. `onFound` learns which recording the words led to. */
export function soundTrack(
  description: string,
  loop: boolean,
  onFound?: (find: string) => void,
): Track {
  const query = new URLSearchParams({ description, loop: String(loop) });
  return {
    id: `sound ${description}`,
    source: async () => {
      const response = await api.audio(`/sounds/preview?${query.toString()}`);
      onFound?.(describeFind(response));
      return response;
    },
  };
}
