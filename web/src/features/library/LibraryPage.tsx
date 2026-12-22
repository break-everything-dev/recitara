import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Link } from "wouter";

import { queries } from "@/api/queries";
import type { ProjectSummary } from "@/api/types";
import { bindingStyle, Cover } from "@/components/Cover";
import { Empty, Loaded } from "@/components/States";
import { nextStep } from "@/model/nextStep";
import { TopBar } from "@/shell/TopBar";

import { BookMenu } from "./BookMenu";
import styles from "./LibraryPage.module.css";

export function LibraryPage() {
  const projects = useQuery(queries.projects());
  return (
    <>
      <TopBar />
      <main className={styles.library}>
        <Loaded query={projects} what="your books">
          {(books) => (books.length === 0 ? <NoBooks /> : <Shelf books={books} />)}
        </Loaded>
      </main>
    </>
  );
}

function NoBooks() {
  return (
    <Empty
      title="Which book would you like to hear?"
      action={
        <Link href="/new" className={styles.start}>
          <Plus aria-hidden />
          New audiobook
        </Link>
      }
    >
      Give Recitara a book, and it finds the characters, gives each a voice and reads every word
      aloud.
    </Empty>
  );
}

function Shelf({ books }: { books: ProjectSummary[] }) {
  const current = books.find((book) => !book.problem);
  const others = books.filter((book) => book !== current);
  return (
    <>
      <h1 className="visually-hidden">Library</h1>
      {current && <CurrentBook book={current} />}
      {others.length > 0 && (
        <section aria-labelledby="others">
          <h2 id="others" className={styles.heading}>
            Your other books
          </h2>
          <ul className={styles.shelf}>
            {others.map((book) => (
              <ShelfBook key={book.id} book={book} />
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

const pathTo = (book: ProjectSummary) => `/books/${book.id}/${nextStep(book).section}`;

/** The book touched last, with the one thing to do next. */
function CurrentBook({ book }: { book: ProjectSummary }) {
  const { status, action, progress } = nextStep(book);
  return (
    <section className={styles.current} style={bindingStyle(book.title)} aria-label="Carry on">
      <Link href={pathTo(book)} className={styles.currentCover} tabIndex={-1} aria-hidden>
        <Cover book={book} />
      </Link>
      <div className={styles.currentWords}>
        <h2>{book.title}</h2>
        {book.author && <p className={styles.author}>{book.author}</p>}
        <p className={styles.status}>{status}</p>
        <Steps done={progress} />
        <div className={styles.actions}>
          <Link href={pathTo(book)} className={styles.carryOn}>
            {action}
          </Link>
          <BookMenu book={book} />
        </div>
      </div>
    </section>
  );
}

function ShelfBook({ book }: { book: ProjectSummary }) {
  const { status, progress } = nextStep(book);
  if (book.problem) {
    return (
      <li className={styles.book}>
        <Cover book={book} />
        <p className={styles.damaged}>{book.problem}</p>
      </li>
    );
  }
  return (
    <li className={styles.book}>
      <Link href={pathTo(book)}>
        <Cover book={book} />
        <span className="visually-hidden">
          {book.title}
          {book.author && ` by ${book.author}`}.
        </span>
        <span className={styles.bookStatus}>{status}</span>
      </Link>
      <Steps done={progress} />
      <BookMenu book={book} />
    </li>
  );
}

const STEPS = ["Text", "Cast and script", "Recording", "Finished"];

/** Four marks: how far a book has come. The words next to it say the same. */
function Steps({ done }: { done: number }) {
  return (
    <span className={styles.steps} aria-hidden>
      {STEPS.map((step, index) => (
        <span key={step} data-done={index < done || undefined} />
      ))}
    </span>
  );
}
