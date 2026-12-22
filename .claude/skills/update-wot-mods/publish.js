async () => {
  const SEND = false;
  const FILES = 'http://127.0.0.1:8791/';
  const EDITABLE = [3, 5];
  const settings = window.__SETTINGS__;
  const headers = { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': settings.csrfToken };
  const call = async (path, method, body) => {
    const isForm = body instanceof FormData;
    const response = await fetch(path, {
      method: method || 'GET', credentials: 'include',
      headers: isForm || !body ? headers : { ...headers, 'Content-Type': 'application/json; charset=utf-8' },
      body: isForm || !body ? body : JSON.stringify(body),
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`${path} answered ${response.status}: ${text.slice(0, 400)}`);
    return text ? JSON.parse(text) : null;
  };
  const owned = async () => call('/api/mods/owner/');
  const mods = await owned();
  if (!Array.isArray(mods)) return 'Not signed in to wgmods.net';
  const plan = await (await fetch(FILES + 'plan.json')).json();
  const report = [];
  for (const job of plan) {
    const say = text => report.push(`${job.name} ${job.version} for ${job.game}: ${text}`);
    try {
      const mod = mods.find(one => one.id === job.mod);
      const game = settings.gameVersions.find(one => one.version === job.game);
      if (!mod) { say('not on this account'); continue; }
      if (!game) { say('WG Mods does not offer this game version yet'); continue; }
      if (mod.versions.some(one => one.version === job.version && one.game_version.id === game.id)) { say('already there'); continue; }
      if (!EDITABLE.includes(mod.state)) { say(`skipped, mod state ${mod.state}`); continue; }
      const ownFile = new RegExp(`${job.id.replace(/\./g, '\\.')}_\\d+(\\.\\d+)*\\.wotmod`, 'g');
      const texts = renew => mod.localizations.map(one => ({
        lang: one.lang.id, title: one.title, description: one.description,
        installation_guide: renew(one.installation_guide || ''),
      }));
      const before = texts(guide => guide);
      const after = texts(guide => guide.replace(/mods\/\d+(\.\d+)+/g, `mods/${job.game}`)
        .replace(ownFile, `${job.id}_${job.version}.wotmod`));
      const guideChanges = JSON.stringify(before) !== JSON.stringify(after);
      if (!SEND) { say(`would upload ${job.file}` + (guideChanges ? ' and update the install steps' : '')); continue; }
      const form = new FormData();
      form.append('source', await (await fetch(FILES + job.file)).blob(), job.file);
      const uploaded = [].concat(await call('/api/mods/mod_file_upload', 'POST', form))[0];
      const page = `/api/mods/${job.mod}/`;
      if (guideChanges) await call(page, 'PATCH', { localizations: after });
      try {
        await call('/api/mods/versions/', 'POST', {
          mod: job.mod, game_version: game.id, version: job.version, is_visible: true,
          temporary_version_file: uploaded.id, temporary_version_file_access_token: uploaded.access_token,
          change_log: job.changelog, comment: job.comment,
        });
      } catch (error) {
        if (guideChanges) await call(page, 'PATCH', { localizations: before });
        throw error;
      }
      const listed = (await owned()).find(one => one.id === job.mod);
      const sent = listed.versions.find(one => one.version === job.version && one.game_version.id === game.id);
      say(sent ? `sent, mod state ${listed.state}, ${sent.version_file_original_name} ${sent.version_file_size} bytes` : 'NOT FOUND after the upload');
    } catch (error) { say('FAILED ' + error.message); }
  }
  return report;
}
