// Talks to the readings API with the page's own session.

export class Api {
  constructor({ api, csrfToken, loginUrl }) {
    this.url = api;
    this.csrfToken = csrfToken;
    this.loginUrl = loginUrl;
  }

  async list() {
    return (await this.request("GET", this.url)).readings;
  }

  add(reading) {
    return this.request("POST", this.url, reading);
  }

  replace(id, reading) {
    return this.request("PUT", `${this.url}${id}/`, reading);
  }

  remove(id) {
    return this.request("DELETE", `${this.url}${id}/`);
  }

  // Returns the answer, or throws an Error with a message fit to show.
  async request(method, url, body) {
    let response;
    try {
      response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json", "X-CSRFToken": this.csrfToken },
        body: body && JSON.stringify(body),
      });
    } catch {
      throw new Error("The server cannot be reached. Nothing was changed.");
    }
    if (response.status === 401) {
      // The session is over, perhaps because the login code was replaced.
      location.assign(`${this.loginUrl}?next=${encodeURIComponent(location.pathname)}`);
      throw new Error("You have been signed out.");
    }
    if (response.status === 204) {
      return null;
    }
    const answer = await response.json().catch(() => null);
    if (!response.ok || !answer) {
      throw new Error(answer?.error?.message ?? "Something went wrong. Try again.");
    }
    return answer;
  }
}
