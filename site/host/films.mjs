// Safari plays a film only if it gets it in parts, and Cloudflare sends the files of a site as a whole. Its cache can cut,
// so a film goes in there first. Nothing else on the site comes by here (`run_worker_first` in wrangler.jsonc).
export default {
  async fetch(request, env) {
    if (request.method !== 'GET') return env.ASSETS.fetch(request)
    // Each time the site goes online, its films get a new place in the cache.
    const place = new URL(request.url), range = request.headers.get('range')
    place.search = `?version=${env.VERSION.id}`
    const asked = new Request(place, { headers: range ? { range } : {} })
    let film = await caches.default.match(asked)
    if (!film) {
      const whole = await env.ASSETS.fetch(new Request(request.url))
      if (whole.status !== 200) return whole
      const headers = new Headers(whole.headers)
      headers.set('cache-control', 'public, max-age=604800')
      // All of it at once, because the cache only cuts what it knows the length of.
      await caches.default.put(new Request(place), new Response(await whole.arrayBuffer(), { headers }))
      film = await caches.default.match(asked)
    }
    if (!film) return env.ASSETS.fetch(request)
    const answer = new Response(film.body, film)
    answer.headers.set('accept-ranges', 'bytes')
    answer.headers.set('cache-control', 'public, max-age=3600')
    return answer
  },
}
