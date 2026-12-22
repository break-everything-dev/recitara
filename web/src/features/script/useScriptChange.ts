import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { showAtOnce } from "@/api/optimistic";
import { queries } from "@/api/queries";
import type { ChapterScript } from "@/api/types";
import { notifyProblem } from "@/components/noticeStore";
import type { ScriptChange } from "@/model/scriptChanges";

/** Carries out changes to a script: at once on the page, one after the other on the server. */
export function useScriptChange(projectId: string, chapter: number) {
  const client = useQueryClient();
  const { queryKey } = queries.script(projectId, chapter);
  const document = at`/projects/${projectId}/script/${chapter}`;
  const mutationKey = ["script", projectId, chapter];
  const onlyOne = () => client.isMutating({ mutationKey }) === 1;
  return useMutation({
    mutationKey,
    scope: { id: mutationKey.join() },
    mutationFn: ({ method, path, body }: ScriptChange) =>
      api.change<unknown>({ document, method, path, body }),
    onMutate: (change) => showAtOnce<ChapterScript>(client, queryKey, change.expect),
    onError: (error, _change, before) => {
      if (onlyOne()) client.setQueryData(queryKey, before);
      notifyProblem(error);
      void client.invalidateQueries({ queryKey });
    },
    onSuccess: (answer, change) => {
      // While another change is on its way, this answer may already be out of date.
      if (onlyOne()) {
        showAtOnce<ChapterScript>(client, queryKey, (script) => change.settle(script, answer));
      }
      void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
      void client.invalidateQueries({ queryKey: queries.project(projectId).queryKey });
    },
  });
}
