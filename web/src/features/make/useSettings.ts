import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { ProductionSettings, ProjectDetail } from "@/api/types";
import { useBook } from "@/shell/BookContext";
import { notifyProblem } from "@/shell/noticeStore";

/** The choices for this book. A change shows at once and is saved in the background. */
export function useSettings() {
  const { id, project } = useBook();
  const client = useQueryClient();
  const { queryKey } = queries.project(id);
  const show = (settings: ProductionSettings) =>
    client.setQueryData<ProjectDetail>(queryKey, (book) => book && { ...book, settings });

  const save = useMutation({
    mutationFn: (settings: ProductionSettings) =>
      api.patch<ProjectDetail>(at`/projects/${id}`, { settings }),
    onMutate: async (settings) => {
      await client.cancelQueries({ queryKey });
      const before = client.getQueryData<ProjectDetail>(queryKey)?.settings;
      show(settings);
      return before;
    },
    onError: (error, _settings, before) => {
      if (before) show(before);
      notifyProblem(error);
    },
    // Another engine or style can put finished chapters out of date.
    onSuccess: () => client.invalidateQueries({ queryKey: ["project", id] }),
  });

  return {
    settings: project.settings,
    change: (changes: Partial<ProductionSettings>) =>
      save.mutate({ ...project.settings, ...changes }),
  };
}
