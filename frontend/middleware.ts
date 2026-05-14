import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import { DEMO_MODE } from "./src/lib/demo-mode";

const isPublicRoute = createRouteMatcher([
  "/",
  "/sign-in(.*)",
  "/sign-up(.*)",
  "/legacy-static(.*)",
]);

const authMiddleware = clerkMiddleware((auth, request) => {
  if (!isPublicRoute(request)) {
    auth().protect();
  }
});

export default DEMO_MODE ? function demoMiddleware() {} : authMiddleware;

export const config = {
  matcher: ["/((?!_next|.*\\..*).*)", "/(api|trpc)(.*)"],
};
