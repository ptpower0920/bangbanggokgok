# 방방곡곡 — 유저 랭킹(리더보드) 서버 연동 가이드

앱의 핵심 목적은 **① 이용자가 가본 곳을 체크하는 것**, **② 이용자 간 순위를 매기는 것**입니다.
현재 앱은 서버·로그인이 없는 **로컬 앱**이라 ①은 기기 `localStorage`(`v_<번호>`)에 저장되고, ②는 아직 실시간으로 동작하지 않습니다.

> ⚠️ **원칙**: 서버가 연결되기 전에는 **어떤 가짜 유저·가짜 순위도 표시하지 않습니다.**
> `www/leaderboard-adapter.js`의 기본(로컬) 어댑터는 `connected:false`와 빈 `rows:[]`를 반환하고,
> 앱의 '유저 랭킹' 탭은 이 값을 그대로 받아 **"서버 연결 전"** 안내와 **내 기록 기준 순위**만 보여 줍니다.

---

## 1. 지금 앱에 들어 있는 것

| 파일 | 역할 |
|---|---|
| `www/leaderboard-adapter.js` | 어댑터 경계. `window.BGLeaderboard.fetchTop()`, `submitMyEntry()`, `setAdapter()`, `rankRows()`, `validateEntry()`, `SCHEMA`, `COLUMNS` 제공 |
| `www/index.html` → `renderLeaderboard()` | 어댑터로 `fetchTop({limit:50})` 호출. `connected === false`면 빈 상태 안내, `true`면 `rows`를 순위표로 렌더. 닉네임은 `localStorage`의 `kt_nick`(이 기기에만 저장) |
| `LEADERBOARD_GUIDE.md` | 이 문서 — 스키마, Supabase SQL, 어댑터 교체 예시, 개인정보 원칙 |

### 앱이 기대하는 데이터 계약
```js
// fetchTop(opts) → Promise<{
//   connected: true,
//   provider: 'supabase' | 'firebase' | ...,
//   rows: [{
//     rank: 1,                 // 없으면 앱이 visited_count·pct 순으로 자동 계산
//     user_id: 'uuid',         // 익명 UUID 권장 (표시에는 닉네임만 사용)
//     nickname: '단비',
//     visited_count: 123,      // 가본 곳 수
//     pct: 0.96,               // 전국 정복률(%) = visited_count / 12820 * 100
//     sido_counts: [3, 0, ...],// 선택: 시·도별 방문 수 17개
//     updated_at: '2026-12-30T00:00:00Z'
//   }]
// }>

// submitMyEntry(entry) → Promise<{ saved: true }>
// entry = { nickname, visited_count, pct, sido_counts, updated_at }
```

---

## 2. 최소 스키마 (제안)

### Supabase (PostgreSQL) 기준
```sql
-- 프로필(공개 표시 이름 + 집계). 연락처·위치·이메일은 저장하지 않습니다.
create table if not exists public.bg_profiles (
  id uuid primary key default gen_random_uuid(),
  nickname text not null check (char_length(nickname) between 1 and 12),
  visited_count integer not null default 0 check (visited_count >= 0),
  pct numeric(5,2) not null default 0 check (pct >= 0 and pct <= 100),
  sido_counts jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);

-- 가본 곳(기기 간 동기화·재계산용). contentid는 TourAPI KorService2의 contentid.
create table if not exists public.bg_visits (
  user_id uuid not null references public.bg_profiles(id) on delete cascade,
  contentid text not null,
  visited_at timestamptz not null default now(),
  primary key (user_id, contentid)
);

-- 익명 인증을 쓸 경우: auth.uid() = id 로 본인 행만 수정
alter table public.bg_profiles enable row level security;
alter table public.bg_visits enable row level security;

create policy "profiles are readable by everyone"
  on public.bg_profiles for select using (true);

create policy "users update own profile"
  on public.bg_profiles for update using (auth.uid() = id) with check (auth.uid() = id);

create policy "users insert own profile"
  on public.bg_profiles for insert with check (auth.uid() = id);

create policy "visits are readable by everyone"
  on public.bg_visits for select using (true);

create policy "users manage own visits"
  on public.bg_visits for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- 서버에서 방문 수를 다시 세어 프로필 집계를 갱신하는 함수 예시
create or replace function public.bg_refresh_profile(p_user uuid)
returns void language sql security definer as $$
  update public.bg_profiles p
     set visited_count = (select count(*) from public.bg_visits v where v.user_id = p_user),
         pct = round((select count(*) from public.bg_visits v where v.user_id = p_user)::numeric / 12820 * 100, 2),
         updated_at = now()
   where p.id = p_user;
$$;

-- 상위 순위(전국 또는 시·도 필터) RPC
create or replace function public.bg_leaderboard_top(p_limit int default 50, p_sido int default null)
returns table (rank bigint, user_id uuid, nickname text, visited_count integer, pct numeric, sido_counts jsonb, updated_at timestamptz)
language sql stable as $$
  select row_number() over (order by p.visited_count desc, p.pct desc, p.updated_at asc) as rank,
         p.id, p.nickname, p.visited_count, p.pct, p.sido_counts, p.updated_at
    from public.bg_profiles p
   where p_sido is null
      or coalesce((p.sido_counts ->> p_sido)::int, 0) > 0
   order by p.visited_count desc, p.pct desc, p.updated_at asc
   limit greatest(1, least(coalesce(p_limit, 50), 200));
$$;

grant execute on function public.bg_leaderboard_top(int, int) to anon, authenticated;
```

> Supabase를 쓸 때는 **anon 키는 공개되어도 되는 키**이지만, 쓰기 권한은 반드시 **익명 인증 + RLS**로 본인 행만 허용하세요.
> 서비스 롤 키(service_role)는 앱에 절대 넣지 않습니다.

### Firebase 대안
- `profiles/{uid}`: `{ nickname, visitedCount, pct, sidoCounts, updatedAt }`
- `profiles/{uid}/visits/{contentid}`: `{ visitedAt }`
- 리더보드: `profiles`를 `visitedCount` 내림차순 쿼리(`limit(50)`), 또는 집계 문서 `leaderboards/top`을 Cloud Function으로 갱신.
- Security Rules: 프로필은 공개 읽기, 본인 uid만 쓰기. 이메일·전화번호 등은 저장하지 않음.

---

## 3. 어댑터 교체 예시 (Supabase)

앱 본체(`index.html`)는 고치지 않고, `leaderboard-adapter.js` 뒤에 아래 스크립트를 한 번 실행하면 됩니다.
(먼저 Supabase JS SDK를 앱에 포함하거나 Capacitor 플러그인으로 연동하세요.)

```js
// 예: www/leaderboard-supabase.js (서버 연결 시 추가)
(async function () {
  const { createClient } = supabase; // supabase-js UMD 번들
  const client = createClient('https://<project>.supabase.co', '<anon-key>');
  const { data: auth } = await client.auth.signInAnonymously();

  window.BGLeaderboard.setAdapter({
    provider: 'supabase',
    connected: true,
    async fetchTop(opts) {
      const { data, error } = await client.rpc('bg_leaderboard_top', {
        p_limit: opts.limit || 50,
        p_sido: opts.sido == null ? null : opts.sido
      });
      if (error) throw error;
      return { connected: true, provider: 'supabase', rows: data || [] };
    },
    async submitMyEntry(entry) {
      const uid = auth.user.id;
      const { error } = await client.from('bg_profiles').upsert({
        id: uid,
        nickname: entry.nickname,
        visited_count: entry.visited_count,
        pct: entry.pct,
        sido_counts: entry.sido_counts || [],
        updated_at: new Date().toISOString()
      });
      if (error) throw error;
      return { saved: true };
    }
  });
})();
```

앱의 `renderLeaderboard()`는 `BGLeaderboard.isConnected()`와 `fetchTop()` 결과를 그대로 쓰므로,
어댑터를 교체하면 '유저 랭킹' 탭의 "서버 연결 전" 안내가 사라지고 유저 순위표가 나타납니다.
(현재 앱 HTML에는 이 예시 스크립트를 넣지 않았습니다 — 서버·키가 없는 상태에서 요청이 나가지 않도록 하기 위함입니다.)

---

## 4. 가본 곳 동기화(선택)
`localStorage`의 `v_<번호>`는 `www/spots.js` 배열의 인덱스입니다. 서버에는 **TourAPI `contentid`**로 저장하는 것이 안전합니다.
기기에서 `visited` Set을 읽어 `spots[번호][4]`(contentid)로 변환한 뒤 `bg_visits`에 넣으면, 데이터가 갱신돼 배열 순서가 바뀌어도 기록이 유지됩니다.

## 5. 개인정보·운영 원칙
- 닉네임 외의 개인정보(이메일·전화번호·위치·연락처)는 요구하지 않습니다. 계정은 **익명 인증(anonymous auth)** 부터 시작하세요.
- **유저 랭킹 서버 연결 전에는 어떤 기록도 외부로 전송하지 않습니다.** 연결 시 `www/privacy.html`과 앱 정보 모달의 개인정보 문구를 먼저 개정하세요.
- 닉네임 필터(욕설·사칭), 신고·차단, 계정 삭제(앱 내 회원 탈퇴)는 스토어 심사 전에 준비하세요(App Store 5.1.1(v), Play 데이터 삭제 요구).
- 순위는 `가본 곳 수` → `전국 정복률` → `최근 갱신` 순으로 정렬하며, 동점 처리 규칙을 일관되게 유지합니다.
