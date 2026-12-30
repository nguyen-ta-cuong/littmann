// www.littmann.dev leads to littmann.dev.
export default {
  fetch(request) {
    const to = new URL(request.url)
    to.protocol = 'https:'
    to.hostname = 'littmann.dev'
    return Response.redirect(to, 301)
  },
}
