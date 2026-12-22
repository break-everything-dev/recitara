import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { Cast, Character } from "@/api/types";
import { notifyProblem } from "@/shell/noticeStore";

const replace = (cast: Cast | undefined, character: Character): Cast | undefined =>
  cast && {
    ...cast,
    characters: cast.characters.map((c) => (c.id === character.id ? character : c)),
  };

/** Changes one entry of the cast: on the page at once, and back again if it fails. */
export function useCharacterActions(projectId: string, characterId: string) {
  const client = useQueryClient();
  const { queryKey } = queries.cast(projectId);
  const path = at`/projects/${projectId}/cast/${characterId}`;

  const show = (character: Character) =>
    client.setQueryData<Cast>(queryKey, (cast) => replace(cast, character));
  const refreshBook = () => {
    void client.invalidateQueries({ queryKey: queries.project(projectId).queryKey });
    void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
  };

  const save = useMutation({
    mutationFn: (character: Character) => api.put<Character>(path, character),
    onMutate: async (character) => {
      await client.cancelQueries({ queryKey });
      const before = client.getQueryData<Cast>(queryKey);
      show(character);
      return before;
    },
    onError: (error, _character, before) => {
      client.setQueryData(queryKey, before);
      notifyProblem(error);
    },
    onSuccess: (character) => {
      show(character);
      refreshBook();
    },
  });

  const recast = useMutation({
    mutationFn: () => api.post<Character>(`${path}/recast`),
    onSuccess: (character) => {
      show(character);
      refreshBook();
    },
    onError: notifyProblem,
  });

  return { save, recast };
}
