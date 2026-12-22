import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "@/api/client";
import { queries } from "@/api/queries";
import type { CatalogueEntry, ProjectDetail } from "@/api/types";
import { Button } from "@/components/Button";
import { TextField } from "@/components/Fields";
import { Loaded, Problem } from "@/components/States";

import styles from "./NewBookPage.module.css";
import { useOpenNewBook } from "./useOpenNewBook";

/** Waits for a pause in typing, so that one search is sent and not ten. */
function useSettled(value: string, delayMs = 400): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return settled;
}

export function FromGutenberg() {
  const [search, setSearch] = useState("");
  const settled = useSettled(search.trim());
  const found = useQuery(queries.gutenberg(settled));
  const add = useOpenNewBook((book: CatalogueEntry) =>
    api.post<ProjectDetail>("/projects/from-gutenberg", { ebook_id: book.id }),
  );
  return (
    <section className={styles.way} aria-labelledby="from-gutenberg">
      <h2 id="from-gutenberg">From Project Gutenberg</h2>
      <p className={styles.soft}>
        More than 70,000 books that are free of copyright in the United States. Laws differ
        elsewhere.
      </p>
      <TextField
        label="Title or author"
        type="search"
        icon={<Search aria-hidden />}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      {add.error && <Problem title="This book could not be fetched">{add.error.message}</Problem>}
      {settled.length > 1 && (
        <Loaded query={found} what="the catalogue">
          {(books) =>
            books.length === 0 ? (
              <p role="status">Nothing found for “{settled}”. Try fewer words.</p>
            ) : (
              <ul className={styles.results}>
                {books.map((book) => (
                  <li key={book.id}>
                    <div>
                      <p className={styles.resultTitle}>{book.title}</p>
                      <p className={styles.soft}>{book.author}</p>
                    </div>
                    <Button
                      size="small"
                      busy={add.isPending && add.variables.id === book.id}
                      disabled={add.isPending}
                      aria-label={`Add ${book.title} to the library`}
                      onClick={() => add.mutate(book)}
                    >
                      Add
                    </Button>
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      )}
    </section>
  );
}
