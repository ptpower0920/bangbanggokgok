/* 방방곡곡 — 유저 랭킹 어댑터 (로컬 기본 구현 + 서버 교체 계약)
   ========================================================================
   지금 앱은 서버·로그인이 없고 '가본 곳' 기록이 기기(localStorage)에만 저장됩니다.
   그래서 이 파일은 가짜 유저 순위를 만들지 않습니다. 기본 상태에서는 connected:false 로
   "아직 서버에 연결되지 않음"을 정직하게 알리고, 서버(Supabase·Firebase 등)를 붙일 때
   앱 본체를 고치지 않고 이 어댑터만 교체하면 되도록 경계·스키마·검증·정렬 규칙을 정의합니다.

   교체 방법 (자세한 내용은 LEADERBOARD_GUIDE.md):
     window.BGLeaderboard.setAdapter({
       provider: 'supabase',
       connected: true,
       // opts: { limit: number, sido: number | null, metric: 'visited' | 'pct' }
       fetchTop: async function (opts) {
         // return { connected:true, provider:'supabase',
         //          rows:[{ nickname, visited_count, pct, updated_at, sido_counts? }] }
       },
       submitMyEntry: async function (entry) {
         // entry: { nickname, visited_count, pct, updated_at, sido_counts }
         // return { saved:true }
       }
     });

   앱은 fetchTop() 결과 rows를 visited_count 내림차순 → pct 내림차순으로 정렬하고
   순위(rank)를 매겨 표시합니다. 서버가 순위를 계산해 rank를 함께 보내도 됩니다.
*/
(function () {
  'use strict';

  var SCHEMA_VERSION = 1;

  /* 서버에 둘 최소 스키마(제안). 개인정보는 닉네임·방문 집계만 저장하고 위치·연락처는 저장하지 않습니다. */
  var SCHEMA = {
    version: SCHEMA_VERSION,
    tables: {
      bg_profiles: {
        primaryKey: 'id',
        columns: ['id', 'nickname', 'visited_count', 'pct', 'sido_counts', 'updated_at'],
        notes: 'id는 익명 UUID 권장. nickname은 1~12자, 누구나 볼 수 있는 공개 표시 이름.'
      },
      bg_visits: {
        primaryKey: ['user_id', 'contentid'],
        columns: ['user_id', 'contentid', 'visited_at'],
        notes: 'contentid는 TourAPI KorService2의 contentid. 가본 곳 체크를 기기 간 동기화할 때 사용.'
      }
    },
    rpc: {
      bg_leaderboard_top: {
        args: { p_limit: 'int (기본 50)', p_sido: 'int | null (0~16, null이면 전국)' },
        returns: ['rank', 'user_id', 'nickname', 'visited_count', 'pct', 'sido_counts', 'updated_at']
      }
    }
  };

  /* 화면에 표시할 열 정의(앱이 그대로 렌더) */
  var COLUMNS = [
    { key: 'rank', label: '순위' },
    { key: 'nickname', label: '닉네임' },
    { key: 'visited_count', label: '가본 곳' },
    { key: 'pct', label: '전국 정복률' }
  ];

  function normalizeEntry(e) {
    e = e || {};
    var vc = Number(e.visited_count);
    var pct = Number(e.pct);
    return {
      rank: Number.isFinite(Number(e.rank)) ? Number(e.rank) : null,
      user_id: e.user_id != null ? String(e.user_id) : null,
      nickname: String(e.nickname == null ? '' : e.nickname).trim().slice(0, 24),
      visited_count: Number.isFinite(vc) && vc >= 0 ? Math.floor(vc) : 0,
      pct: Number.isFinite(pct) && pct >= 0 ? pct : 0,
      sido_counts: (e.sido_counts && typeof e.sido_counts === 'object') ? e.sido_counts : null,
      updated_at: e.updated_at || null
    };
  }

  function validateEntry(e) {
    var errors = [];
    var n = normalizeEntry(e);
    if (!n.nickname) errors.push('nickname_required');
    if (n.nickname.length > 12) errors.push('nickname_too_long');
    if (n.visited_count < 0) errors.push('visited_count_negative');
    if (n.pct < 0 || n.pct > 100) errors.push('pct_out_of_range');
    return { ok: errors.length === 0, errors: errors, entry: n };
  }

  function rankRows(rows) {
    var list = (rows || []).map(normalizeEntry);
    list.sort(function (a, b) {
      return (b.visited_count - a.visited_count) || (b.pct - a.pct) ||
        String(a.nickname).localeCompare(String(b.nickname), 'ko');
    });
    for (var i = 0; i < list.length; i++) {
      if (list[i].rank == null) list[i].rank = i + 1;
    }
    return list;
  }

  /* 기본값: 로컬 전용. 유저가 없으므로 빈 목록을 정직하게 반환합니다. */
  var localAdapter = {
    provider: 'local',
    connected: false,
    fetchTop: function () {
      return Promise.resolve({ connected: false, provider: 'local', rows: [] });
    },
    submitMyEntry: function () {
      return Promise.resolve({ saved: false, reason: 'local_only' });
    }
  };

  var active = localAdapter;

  function setAdapter(next) {
    if (!next || typeof next.fetchTop !== 'function') {
      throw new Error('BGLeaderboard.setAdapter: fetchTop 함수가 필요합니다.');
    }
    active = {
      provider: next.provider || 'custom',
      connected: !!next.connected,
      fetchTop: next.fetchTop,
      submitMyEntry: typeof next.submitMyEntry === 'function' ? next.submitMyEntry : function () {
        return Promise.resolve({ saved: false, reason: 'not_implemented' });
      }
    };
    return true;
  }

  function resetAdapter() { active = localAdapter; }

  async function fetchTop(opts) {
    opts = opts || {};
    var req = { limit: opts.limit || 50, sido: (opts.sido == null ? null : opts.sido), metric: opts.metric || 'visited' };
    try {
      var res = await active.fetchTop(req);
      var connected = !!(res && res.connected);
      var rows = (res && Array.isArray(res.rows)) ? rankRows(res.rows) : [];
      return { connected: connected, provider: (res && res.provider) || active.provider, rows: rows };
    } catch (err) {
      return { connected: !!active.connected, provider: active.provider, rows: [], error: String(err && err.message || err) };
    }
  }

  async function submitMyEntry(entry) {
    var v = validateEntry(entry);
    if (!v.ok) return { saved: false, reason: v.errors.join(',') };
    if (!active.connected) return { saved: false, reason: 'local_only' };
    try {
      return await active.submitMyEntry(v.entry);
    } catch (err) {
      return { saved: false, reason: String(err && err.message || err) };
    }
  }

  window.BGLeaderboard = {
    SCHEMA_VERSION: SCHEMA_VERSION,
    SCHEMA: SCHEMA,
    COLUMNS: COLUMNS,
    isConnected: function () { return !!active.connected; },
    provider: function () { return active.provider; },
    fetchTop: fetchTop,
    submitMyEntry: submitMyEntry,
    setAdapter: setAdapter,
    resetAdapter: resetAdapter,
    normalizeEntry: normalizeEntry,
    validateEntry: validateEntry,
    rankRows: rankRows
  };
})();
