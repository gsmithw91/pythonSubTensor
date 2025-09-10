import React from 'react';
import { render, cleanup } from '@testing-library/react';
import LoggedView from '../components/LoggedView';

beforeEach(() => {
  // Enable logs for TestView only
  localStorage.setItem('LOG_ENABLED', '1');
  localStorage.setItem('LOG_LEVEL', 'debug');
  localStorage.setItem('LOG_COMPONENTS', 'TestView');

  // Make rAF synchronous for the test
  jest.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => {
    cb(0);
    return 1;
  });
  jest.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

  // Silence actual console noise while tracking calls
  jest.spyOn(console, 'debug').mockImplementation(() => {});
  jest.spyOn(console, 'info').mockImplementation(() => {});
});

afterEach(() => {
  jest.restoreAllMocks();
  cleanup();
});

test('LoggedView mounts and logs', () => {
  render(
    <LoggedView name="TestView">
      <div>child</div>
    </LoggedView>
  );
  // Should have produced some console calls due to mount/perf
  expect(console.info).toHaveBeenCalled();
});

