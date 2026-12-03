import type { ReactNode } from 'react';
import { QueryState } from '@/components/Screen';

const { renderToStaticMarkup } = jest.requireActual<{
  renderToStaticMarkup: (node: ReactNode) => string;
}>('react-dom/server');

// Keep the real query-state gate; substitute only native surfaces and device hooks for SSR.
jest.mock('react-native', () => ({
  View: ({ children }: { children: React.ReactNode }) => children,
  StyleSheet: { create: (styles: unknown) => styles, hairlineWidth: 1 },
}));
jest.mock('expo-router/js-tabs', () => ({ BottomTabBarHeightContext: null }));
jest.mock('react-native-safe-area-context', () => ({ useSafeAreaInsets: () => ({}) }));
jest.mock('@/api/hooks', () => ({ requestSync: jest.fn() }));
jest.mock('@/lib/pull', () => ({ useWebPull: jest.fn() }));
jest.mock('@/lib/platform', () => ({ floatingTabBar: false }));
jest.mock('@/components/PressableScale', () => ({
  PressableScale: ({ children }: { children: React.ReactNode }) => children,
}));
jest.mock('@/components/Skeleton', () => ({ Skeleton: () => null }));
jest.mock('@/components/Text', () => ({
  Text: ({ children }: { children: React.ReactNode }) => children,
}));
jest.mock('@/theme', () => ({ useColors: () => ({}), column: {}, radius: {}, spacing: {} }));

describe('FM-22: fail-safe screen state', () => {
  it.each([
    'Could not reach the server.',
    'The server took too long to answer.',
    'Request failed (503).',
    'The server returned an unreadable response. Please try again.',
    'The server returned incomplete or incompatible daily figures. Please try again.',
    'The server returned figures for a different requested date. Please try again.',
  ])('shows the error and retry instead of cached or partial figures: %s', (message) => {
    const children = jest.fn(() => <span>cached figure that must not appear</span>);
    const html = renderToStaticMarkup(
      <QueryState query={{ isPending: false, error: new Error(message), refetch: jest.fn() }}>
        {children}
      </QueryState>,
    );
    expect(html).toContain('Could not load this');
    expect(html).toContain(message);
    expect(html).toContain('Try again');
    expect(html).not.toContain('cached figure');
    expect(children).not.toHaveBeenCalled();
  });

  it('renders the normal answer after a successful retry', () => {
    const html = renderToStaticMarkup(
      <QueryState query={{ isPending: false, error: null, refetch: jest.fn() }}>
        {() => <span>current complete figures</span>}
      </QueryState>,
    );
    expect(html).toContain('current complete figures');
    expect(html).not.toContain('Could not load this');
  });
});
