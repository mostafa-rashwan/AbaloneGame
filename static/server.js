// Plays through the Django server, which keeps the game in the session.

const backend = {
  errorMessage: "The server did not answer. Check that it is running, then try again.",

  load() {
    return JSON.parse(document.getElementById("state").textContent);
  },

  async send(action, move) {
    const response = await fetch(document.body.dataset[action], {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value,
      },
      body: JSON.stringify(move),
    });
    if (response.status === 409) {
      // Another tab played on, or the session ended: show what the server has.
      location.reload();
      return new Promise(() => {});
    }
    if (!response.ok) throw new Error(`${action} answered ${response.status}`);
    return response.json();
  },
};
