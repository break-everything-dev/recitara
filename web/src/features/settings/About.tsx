import { useQuery } from "@tanstack/react-query";

import { queries } from "@/api/queries";
import { Loaded, Problem } from "@/components/States";

import styles from "./SettingsPage.module.css";

export function About() {
  const health = useQuery(queries.health());
  return (
    <section className={styles.section} aria-labelledby="about">
      <h2 id="about">About Recitara</h2>
      <Loaded query={health} what="the version">
        {({ version, ffmpeg, ffmpeg_help }) => (
          <>
            {!ffmpeg && (
              <Problem title="The program ffmpeg is missing">
                Without it Recitara cannot write audio files.{" "}
                {ffmpeg_help || "Install ffmpeg and start Recitara again."}
              </Problem>
            )}
            <p>
              Version {version}. Free software under the MIT licence. The name comes from the Latin{" "}
              <i>recitare</i>, to read aloud.
            </p>
          </>
        )}
      </Loaded>
      <p className={styles.soft}>
        Set in Besley, Cabin and Literata, all under the SIL Open Font Licence. Symbols by Lucide,
        ISC licence. <a href="/licences.txt">Read the licences of everything in this app</a>. Every
        speech engine names its own licence above, and every recording lists the sounds it uses.
      </p>
    </section>
  );
}
