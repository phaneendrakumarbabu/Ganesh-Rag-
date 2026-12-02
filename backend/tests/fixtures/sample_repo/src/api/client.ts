export interface UserProfile {
  id: string;
  username: string;
  email: string;
}

export class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  async fetchUser(id: string): Promise<UserProfile> {
    const response = await fetch(`${this.baseUrl}/users/${id}`);
    if (!response.ok) {
      throw new Error(`Failed to fetch user with id: ${id}`);
    }
    return response.json();
  }
}
