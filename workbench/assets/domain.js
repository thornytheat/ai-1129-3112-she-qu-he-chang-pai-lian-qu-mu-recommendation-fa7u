function visualization(rows) {
  if (!rows.length) return '<p class="empty">没有可对照的谱面音域。</p>';
  const scale = value => Math.max(0, Math.min(100, (value - 48) / 36 * 100));
  return `<div class="staff-scale"><span>C3</span><span>C4</span><span>C5</span><span>G5</span></div>${rows.map(row=>{const e=row.evidence;const shifted=e.key_shift?`<u style="--first:${scale(e.shifted_floor)}%;--last:${scale(e.shifted_ceiling)}%"></u>`:'';const range=e.key_shift?`${e.floor_note}–${e.ceiling_note}⇢${e.shifted_floor}–${e.shifted_ceiling}`:`${e.floor_note}–${e.ceiling_note}`;return `<button type="button" class="staff" data-id="${text(row.id)}"><strong>${text(row.title)}</strong><i style="--first:${scale(e.floor_note)}%;--last:${scale(e.ceiling_note)}%">${shifted}</i><small>${range}</small></button>`;}).join('')}`;
}
function evidenceFor(row) {
  const e=row.evidence;
  const lines=[['声部',e.part_names],['开练调',e.key_label],['音域',`${e.floor_note}–${e.ceiling_note} MIDI`]];
  if (e.key_shift) lines.push(['移后音域',`${e.shifted_floor}–${e.shifted_ceiling} MIDI`],['换调加时',`+${e.rekey_extra_minutes} 分钟`]);
  lines.push(['排练',`${e.effective_minutes ?? e.rehearsal_minutes} 分钟`],['余量',`${e.key_margin ?? e.range_margin} 半音`],['语言',e.language],['曲风',e.style_matches]);
  if (e.transpose_limit!=null) lines.push(['移调许可',`±${e.transpose_limit} 半音`]);
  return evidenceCard(row,lines);
}
