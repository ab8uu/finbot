import { createBrowserRouter } from 'react-router-dom';

import { HomeRoute } from './HomeRoute';

export const router = createBrowserRouter([{ path: '/', element: <HomeRoute /> }]);
