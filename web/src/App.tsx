import { QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Redirect, Route, Switch, useLocation } from "wouter";

import { onServerReturn } from "./api/connection";
import { createQueryClient } from "./api/queryClient";
import { LibraryPage } from "./features/library/LibraryPage";
import { NewBookPage } from "./features/newbook/NewBookPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { BookPages } from "./shell/BookPages";
import { ConnectionBanner } from "./shell/ConnectionBanner";
import { ErrorBoundary } from "./shell/ErrorBoundary";
import { Notices } from "./components/Notices";

interface BookPath extends Record<string, string | undefined> {
  id: string;
  section?: string;
  part?: string;
}

export function App() {
  const [client] = useState(createQueryClient);
  const [location] = useLocation();
  useEffect(() => onServerReturn(() => void client.invalidateQueries()), [client]);
  return (
    <QueryClientProvider client={client}>
      <ConnectionBanner />
      <ErrorBoundary resetKey={location}>
        <Switch>
          <Route path="/" component={LibraryPage} />
          <Route path="/new" component={NewBookPage} />
          <Route path="/settings" component={SettingsPage} />
          <Route<BookPath> path="/books/:id/:section?/:part?">
            {({ id, section, part }) => <BookPages id={id} section={section} part={part} />}
          </Route>
          <Route>
            <Redirect to="/" replace />
          </Route>
        </Switch>
      </ErrorBoundary>
      <Notices />
    </QueryClientProvider>
  );
}
