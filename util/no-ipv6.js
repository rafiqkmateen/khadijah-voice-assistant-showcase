// Preload: make Playwright's IPv6 lookup return nothing, so only IPv4 addresses are tried.
const dns = require('dns');
const orig = dns.promises.lookup;
dns.promises.lookup = function (host, opts) {
  if (opts && typeof opts === 'object' && opts.family === 6) return Promise.resolve([]);
  return orig.apply(this, arguments);
};
