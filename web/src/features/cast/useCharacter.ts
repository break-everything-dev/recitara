import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { showAtOnce } from "@/api/optimistic";
import { queries } from "@/api/queries";
import type { Cast, Character } from "@/api/types";
import { notifyProblem } from "@/components/noticeStore";

const find = (cast: Cast | undefined, id: string) => cast?.characters.find((c) => c.id === id);

/** Changes one entry of the cast: on the page at once, and on the server in the background. */
export function useCharacterActions(projectId: string, characterId: string) {
  const client = useQueryClient();
  const { queryKey } = queries.cast(projectId);
  const whole = at`/projects/${projectId}/cast`;
  const document = at`/projects/${projectId}/cast/${characterId}`;
  const mutationKey = ["character", projectId, characterId];

  const show = (character: Character) =>
    showAtOnce<Cast>(client, queryKey, (cast) => ({
      ...cast,
      characters: cast.characters.map((c) => (c.id === character.id ? character : c)),
    }));
  const onlyOne = () => client.isMutating({ mutationKey }) === 1;
  const refreshBook = () => {
    void client.invalidateQueries({ queryKey });
    void client.invalidateQueries({ queryKey: queries.project(projectId).queryKey });
    void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
  };

  const save = useMutation({
    mutationKey,
    // One after the other: an entry is always sent whole, and the last word has to win.
    scope: { id: mutationKey.join() },
    mutationFn: (character: Character) =>
      api.change<Character>({ document, whole, method: "PUT", body: character }),
    onMutate: (character) => ({ before: find(show(character), characterId) }),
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
    mutationFn: () =>
      api.change<Character>({ document, whole, method: "POST", path: "/recast", body: null }),
    onSuccess: (character) => {
      show(character);
      refreshBook();
    },
    onError: notifyProblem,
  });

  return { save, recast };
}
