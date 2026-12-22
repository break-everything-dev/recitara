import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { showAtOnce } from "@/api/optimistic";
import { queries } from "@/api/queries";
import type { ProductionSettings, ProjectDetail } from "@/api/types";
import { useBook } from "@/shell/BookContext";
import { notifyProblem } from "@/components/noticeStore";

/** Any part of the settings, down to a single value inside a group. */
export type SettingsChange = {
  [Key in keyof ProductionSettings]?: ProductionSettings[Key] extends unknown[] | string | number
    ? ProductionSettings[Key]
    : Partial<ProductionSettings[Key]>;
};

function applyChange(settings: ProductionSettings, change: SettingsChange): ProductionSettings {
  return {
    ...settings,
    ...change,
    soundscape: { ...settings.soundscape, ...change.soundscape },
    pauses: { ...settings.pauses, ...change.pauses },
    validation: { ...settings.validation, ...change.validation },
    output: { ...settings.output, ...change.output },
  };
}

/**
 * The choices for this book. A change shows at once and is saved in the background.
 *
 * Only the changed values are sent, so two quick changes cannot undo each other.
 */
export function useSettings() {
  const { id, project } = useBook();
  const client = useQueryClient();
  const { queryKey } = queries.project(id);
  const mutationKey = ["settings", id];

  const save = useMutation({
    mutationKey,
    mutationFn: (settings: SettingsChange) =>
      api.patch<ProjectDetail>(at`/projects/${id}`, { settings }),
    onMutate: (change) => {
      showAtOnce<ProjectDetail>(client, queryKey, (book) => ({
        ...book,
        settings: applyChange(book.settings, change),
      }));
    },
    onError: notifyProblem,
    // Another engine or style can put finished chapters out of date. While more changes are
    // on their way, an answer from the server would show an older state.
    onSettled: () => {
      if (client.isMutating({ mutationKey }) === 1) {
        void client.invalidateQueries({ queryKey: ["project", id] });
      }
    },
  });

  return { settings: project.settings, change: save.mutate };
}
