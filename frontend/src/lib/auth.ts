import { auth } from "@clerk/nextjs/server";

export async function getClerkToken() {
  const { getToken } = auth();
  return getToken();
}

export async function getClerkAuthHeaders(
  initHeaders?: HeadersInit,
): Promise<Headers> {
  const headers = new Headers(initHeaders);
  const token = await getClerkToken();

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  return headers;
}
