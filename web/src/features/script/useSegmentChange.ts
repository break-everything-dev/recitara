import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { ChapterScript, Segment, SegmentPatch } from "@/api/types";
import { notifyProblem } from "@/shell/noticeStore";

interface Change {
  segment: Segment;
  patch: SegmentPatch;
}

/** What the server will make of a change; shown until it answers. */
export function applyPatch(segment: Segment, { speaker, delivery }: SegmentPatch): Segment {
  return {
    ...segment,
    ...(speaker ? { speaker, speaker_basis: "user" as const, speaker_confidence: 1 } : {}),
    ...(delivery ? { delivery: { ...delivery, basis: "user" as const, evidence: [] } } : {}),
  };
}

/** Changes who speaks a line, or how. */
export function useSegmentChange(projectId: string, chapter: number) {
  const client = useQueryClient();
  const { queryKey } = queries.script(projectId, chapter);
  const show = (segment: Segment) =>
    client.setQueryData<ChapterScript>(
      queryKey,
      (script) =>
        script && {
          ...script,
          segments: script.segments.map((s) => (s.id === segment.id ? segment : s)),
        },
    );
  return useMutation({
    mutationFn: ({ segment, patch }: Change) =>
      api.patch<Segment>(
        at`/projects/${projectId}/script/${chapter}/segments/${segment.id}`,
        patch,
      ),
    onMutate: async ({ segment, patch }) => {
      await client.cancelQueries({ queryKey });
      show(applyPatch(segment, patch));
    },
    onError: (error, { segment }) => {
      show(segment);
      notifyProblem(error);
    },
    onSuccess: (segment) => {
      show(segment);
      void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
      void client.invalidateQueries({ queryKey: queries.project(projectId).queryKey });
    },
  });
}
