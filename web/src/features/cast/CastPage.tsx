import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "wouter";

import { isMissing } from "@/api/queryClient";
import { queries } from "@/api/queries";
import type { Cast } from "@/api/types";
import { Marked } from "@/components/Basis";
import { Select, TextField } from "@/components/Fields";
import { Empty, Loaded } from "@/components/States";
import { BASIS_WORDS } from "@/model/basis";
import { type CastFilter, filterCast, FILTERS, groupByRole, ROLE_HEADINGS } from "@/model/castList";
import { count } from "@/model/format";
import { assignColours } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import styles from "./CastPage.module.css";
import { CastRow } from "./CastRow";
import { CastTransfer } from "./CastTransfer";
import { CharacterPanel } from "./CharacterPanel";

export function CastPage({ selected }: { selected: string | undefined }) {
  const { id } = useBook();
  const cast = useQuery(queries.cast(id));
  if (cast.error && isMissing(cast.error)) return <NoCast />;
  return (
    <div className={styles.page}>
      <Loaded query={cast} what="the cast">
        {(data) => <Company cast={data} selected={selected} />}
      </Loaded>
    </div>
  );
}

function NoCast() {
  const { id } = useBook();
  return (
    <div className={styles.page}>
      <Empty
        title="Nobody is on stage yet"
        action={
          <Link href={`/books/${id}/text`} className={styles.start}>
            Go to the first reading
          </Link>
        }
      >
        The characters appear here once the book has been read for the first time.
      </Empty>
    </div>
  );
}

function Company({ cast, selected }: { cast: Cast; selected: string | undefined }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<CastFilter>("all");
  const { characters } = cast;
  const colours = useMemo(() => assignColours(characters), [characters]);
  const shown = filterCast(characters, query, filter);
  const groups = groupByRole(shown);
  const open = characters.find((c) => c.id === selected) ?? groups[0]?.[1][0] ?? characters[0];
  const mostLines = Math.max(
    ...characters.filter((c) => c.role !== "narrator").map((c) => c.line_count),
    1,
  );

  return (
    <div className={styles.layout} data-selected={selected ? true : undefined}>
      <section className={styles.list} aria-labelledby="cast-title">
        <header className={styles.head}>
          <div className={styles.titleRow}>
            <h1 id="cast-title">Cast</h1>
            <CastTransfer cast={cast} />
          </div>
          <div className={styles.tools}>
            <TextField
              label="Find a character"
              type="search"
              icon={<Search aria-hidden />}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
            <Select
              label="Show"
              value={filter}
              options={Object.entries(FILTERS) as [CastFilter, string][]}
              onChange={setFilter}
            />
          </div>
          <p className={styles.legend}>
            <span>How we know:</span>
            {(["documented", "inferred", "user"] as const).map((basis) => (
              <Marked key={basis} basis={basis}>
                {BASIS_WORDS[basis].label}
              </Marked>
            ))}
          </p>
        </header>
        {shown.length === 0 && (
          <p role="status">
            Nobody matches. {count(characters.length, "voice")} are in this book altogether.
          </p>
        )}
        {groups.map(([role, members]) => (
          <section key={role} aria-label={ROLE_HEADINGS[role]} className={styles.group}>
            {role !== "narrator" && <h2>{ROLE_HEADINGS[role]}</h2>}
            <ul>
              {members.map((character) => (
                <CastRow
                  key={character.id}
                  character={character}
                  colour={colours.get(character.id)}
                  share={character.line_count / mostLines}
                  current={character.id === open?.id}
                />
              ))}
            </ul>
          </section>
        ))}
      </section>
      {open && (
        <CharacterPanel key={open.id} cast={cast} character={open} colour={colours.get(open.id)} />
      )}
    </div>
  );
}
