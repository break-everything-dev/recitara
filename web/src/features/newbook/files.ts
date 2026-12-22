/** Turns whatever was dropped or chosen into a list of book files. */

export interface BookFile {
  file: File;
  /** Path inside the dropped folder, so that chapters keep their order and names. */
  path: string;
}

export const ACCEPTED = [".epub", ".txt", ".md", ".html", ".htm", ".xhtml", ".docx", ".pdf"];

const byName = new Intl.Collator("en-GB", { numeric: true });

const isBookFile = ({ path }: BookFile) =>
  ACCEPTED.some((ending) => path.toLowerCase().endsWith(ending)) &&
  !path.split("/").some((part) => part.startsWith("."));

export interface Selection {
  files: BookFile[];
  /** Names of files we cannot read, so nobody wonders where they went. */
  ignored: string[];
}

/** Sorts "Chapter 2" before "Chapter 10" and sets aside what is not a book. */
export function select(files: readonly BookFile[]): Selection {
  return {
    files: files.filter(isBookFile).toSorted((a, b) => byName.compare(a.path, b.path)),
    ignored: files.filter((file) => !isBookFile(file)).map(({ path }) => path),
  };
}

export const fromInput = (list: FileList | null): BookFile[] =>
  [...(list ?? [])].map((file) => ({ file, path: file.webkitRelativePath || file.name }));

/** Reads dropped files and, unlike `DataTransfer.files`, the insides of dropped folders. */
export async function fromDrop(items: DataTransferItemList): Promise<BookFile[]> {
  // The list is emptied as soon as the event is over, so take the entries first.
  const entries = [...items].flatMap((item) => item.webkitGetAsEntry() ?? []);
  return (await Promise.all(entries.map(readEntry))).flat();
}

async function readEntry(entry: FileSystemEntry): Promise<BookFile[]> {
  if (entry.isFile) {
    const file = await new Promise<File>((resolve, reject) =>
      (entry as FileSystemFileEntry).file(resolve, reject),
    );
    return [{ file, path: entry.fullPath.replace(/^\//, "") }];
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader();
  const found: BookFile[] = [];
  // A folder is handed over in batches; an empty batch means that was all.
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) =>
      reader.readEntries(resolve, reject),
    );
    if (batch.length === 0) return found;
    found.push(...(await Promise.all(batch.map(readEntry))).flat());
  }
}

/** Plain text of the first file, if it is a kind we can show without the server. */
export async function plainText({ files }: Selection): Promise<string> {
  const first = files[0];
  return first && /\.(txt|md)$/i.test(first.path) ? first.file.text() : "";
}
