import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { showAtOnce } from "@/api/optimistic";
import { queries } from "@/api/queries";
import type { Cast, Character } from "@/api/types";
import { notifyProblem } from "@/components/noticeStore";

/** Changes one entry of the cast: on the page at once, and on the server in the background. */
export function useCharacterActions(projectId: string, characterId: string) {
  const client = useQueryClient();
  const { queryKey } = queries.cast(projectId);
  const path = at`/projects/${projectId}/cast/${characterId}`;
  const mutationKey = ["character", projectId, characterId];

  const show = (character: Character) =>
    showAtOnce<Cast>(client, queryKey, (cast) => ({
      ...cast,
      characters: cast.characters.map((c) => (c.id === character.id ? character : c)),
    }));
  const onlyOne = () => client.isMutating({ mutationKey }) === 1;
  const refreshBook = () => {
    void client.invalidateQueries({ queryKey: queries.project(projectId).queryKey });
    void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
  };

  const save = useMutation({
    mutationKey,
    // One after the other: an entry is always sent whole, and the last word has to win.
    scope: { id: mutationKey.join() },
    mutationFn: (character: Character) => api.put<Character>(path, character),
    onMutate: show,
    onError: (error) => {
      notifyProblem(error);
      void client.invalidateQueries({ queryKey });
    },
    onSuccess: (character) => {
      // While another change is on its way, this answer is already out of date.
      if (onlyOne()) show(character);
      refreshBook();
    },
  });

  const recast = useMutation({
    mutationKey,
    scope: { id: mutationKey.join() },
    mutationFn: () => api.post<Character>(`${path}/recast`),
    onSuccess: (character) => {
      show(character);
      refreshBook();
    },
    onError: notifyProblem,
  });

  return { save, recast };
}
