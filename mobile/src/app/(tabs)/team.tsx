import { Redirect } from 'expo-router';

/** The old Team tab, kept so links to it still work: its parts are now Overview, Metrics and Actions. */
export default function TeamRedirect() {
  return <Redirect href="/overview" />;
}
