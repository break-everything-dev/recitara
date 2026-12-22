import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useLocation } from "wouter";

import { queries } from "@/api/queries";
import type { ProjectDetail } from "@/api/types";

/** Creates a book and, once it is on the shelf, opens it at its text. */
export function useOpenNewBook<Input>(create: (input: Input) => Promise<ProjectDetail>) {
  const [, navigate] = useLocation();
  const client = useQueryClient();
  return useMutation({
    mutationFn: create,
    onSuccess: (project) => {
      client.setQueryData(queries.project(project.id).queryKey, project);
      void client.invalidateQueries({ queryKey: queries.projects().queryKey });
      navigate(`/books/${project.id}/text`);
    },
  });
}
