import { createContext, useContext } from "react";

import type { ChapterInfo, Job, ProjectDetail } from "@/api/types";

export interface OpenBook {
  id: string;
  project: ProjectDetail;
  chapters: ChapterInfo[];
  /** The latest job of this book, running or over. */
  job: Job | null;
}

const BookContext = createContext<OpenBook | null>(null);

export const BookProvider = BookContext.Provider;

/** The book whose pages are open. */
export function useBook(): OpenBook {
  const book = useContext(BookContext);
  if (!book) throw new Error("useBook only works inside the pages of a book");
  return book;
}
