--[[
Tests for Module:Dynasties.

Three queries per sport per page, what each family's numbers line says, and the CSS
order its tile gets. The numbers against production are checked by compare_dynasties.py.

Run from the repository root:
    lua5.1 infra/lua_modules/tests/test_dynasties.lua
]]

package.path = 'infra/lua_modules/tests/?.lua;' .. package.path
local stub = require('stub_mw')

local passed, failed = 0, 0

local function check(name, body)
	stub.install()
	local ok, message = pcall(body, stub.loadModule('Module:Dynasties'))
	if ok then
		passed = passed + 1
	else
		failed = failed + 1
		print(string.format('FAIL  %s\n        %s', name, tostring(message)))
	end
end

local function equals(actual, expected, what)
	if actual ~= expected then
		error(string.format('%s\n        expected: %s\n        actual:   %s',
			what or 'mismatch', tostring(expected), tostring(actual)), 0)
	end
end

local function contains(text, piece, what)
	if not tostring(text):find(piece, 1, true) then
		error(string.format('%s\n        missing: %s\n        in:      %s',
			what or 'not found', piece, tostring(text)), 0)
	end
end

local function played(name, games, first, last)
	return { name = name, games = tostring(games), first = first, last = last }
end

local function coached(name, first, last)
	return { name = name, first = first, last = last }
end

--- Queue one sport's three answers: players, coaches, the latest season's start.
local function sportReturns(players, coaches, seasonStart)
	stub.willReturn(players or {})
	stub.willReturn(coaches or {})
	stub.willReturn({ { season = '2026/27', start = seasonStart or '2026-07-16' } })
end

local function args(sport, people, unlinked)
	return { ['ענף'] = sport, ['אנשים'] = people, ['ללא דף'] = unlinked }
end

--- A tile on the page so far: the first call starts a page, later ones keep its variables.
local function tile(module, entry, sport, people, unlinked, samePage)
	local make = samePage and stub.newFrameKeepingVariables or stub.newFrame
	return module[entry](make({}, args(sport, people, unlinked)))
end

check('football asks for players, coaches and the season, grouped per person', function(module)
	sportReturns({ played('אבי כהן', 300, '1973-09-01', '1988-05-01') })
	tile(module, 'period', 'כדורגל', '[[אבי כהן]]')
	equals(#stub.calls, 3, 'three queries')
	equals(stub.calls[1].tables, 'Games_Events', 'player table')
	equals(stub.calls[1].fields,
		'PlayerName=name, MIN(Date)=first, MAX(Date)=last, COUNT(DISTINCT _pageName)=games', 'player fields')
	equals(stub.calls[1].options.where, 'Team=1 AND EventType IN (1,5)', 'player where')
	equals(stub.calls[1].options.groupBy, 'PlayerName', 'player group')
	equals(stub.calls[2].tables, 'Football_Games', 'coach table')
	equals(stub.calls[2].options.groupBy, 'CoachMaccabi', 'coach group')
	equals(stub.calls[3].tables, 'Football_Games', 'season table')
	equals(stub.calls[3].options.orderBy, 'Season DESC', 'latest season first')
	equals(stub.calls[3].options.groupBy, 'Season', 'season group')
end)

check('basketball and volleyball join their games and count played games only', function(module)
	sportReturns()
	tile(module, 'period', 'כדורסל', '[[כדורסל:א]]')
	equals(stub.calls[1].tables, 'Basketball_Player_Game_Events_Summary=E, Basketball_Games=G', 'tables')
	equals(stub.calls[1].options.join, 'E._pageName=G._pageName', 'join')
	equals(stub.calls[1].options.where, 'E.Team=1 AND E.IsPlayed=1', 'where')
	equals(stub.calls[2].tables, 'Basketball_Games', 'coach table')
	sportReturns()
	tile(module, 'period', 'כדורעף', '[[כדורעף:א]]')
	equals(stub.calls[4].tables, 'Volleyball_Players_Game_Events=E, Volleyball_Games=G', 'tables')
	equals(stub.calls[4].options.where, 'E.Team=1 AND E.IsPlayed=1', 'where')
	equals(stub.calls[5].tables, 'Volleyball_Games', 'coach table')
end)

check('a family sums its members and spans their years', function(module)
	sportReturns({ played('אבי כהן', 300, '1973-09-01', '1988-05-01'),
		played('תמיר כהן', 255, '1995-08-01', '2006-05-01') })
	local line = tile(module, 'period', 'כדורגל', '[[אבי כהן]] ובנו [[תמיר כהן|תמיר]]')
	equals(line, '<div class="dynasty-period">555 הופעות במכבי · <span class="dynasty-years">1973–2006</span></div>',
		'line')
end)

check('the sport namespace and unlinked names find their records', function(module)
	sportReturns({ played('דייוויד בלאט', 10, '1981-01-01', '1982-01-01'),
		played('יוסי לוי', 5, '1990-01-01', '1991-01-01') })
	local line = tile(module, 'period', 'כדורסל', '[[כדורסל:דייוויד בלאט|דיוויד בלאט]] ואחיו יוסי', ' יוסי לוי , ')
	contains(line, '15 הופעות', 'both counted')
end)

check('rows without a name or a date are skipped, not an error', function(module)
	sportReturns({ { games = '3', first = '1950-01-01', last = '1951-01-01' },
		{ name = 'בלי תאריך', games = '2' },
		played('א', 7, '1960-01-01', '1961-01-01') },
		{ { first = '1970-01-01', last = '1971-01-01' }, { name = 'מאמן בלי תאריך' } })
	contains(tile(module, 'period', 'כדורגל', '[[א]]'), '7 הופעות', 'the named record')
	equals(tile(module, 'period', 'כדורגל', '[[בלי תאריך]]', nil, true), '', 'no date, no record')
	equals(tile(module, 'order', 'כדורגל', '[[מאמן בלי תאריך]]', nil, true), '1000000', 'no record')
end)

check('a person named twice is counted once', function(module)
	sportReturns({ played('אבי כהן', 300, '1973-09-01', '1988-05-01') })
	local line = tile(module, 'period', 'כדורגל', '[[אבי כהן]] ו[[אבי כהן|אבי]]', 'אבי כהן')
	contains(line, '300 הופעות', 'once')
end)

check('one game, one year, and a member who still plays', function(module)
	sportReturns({ played('א', 1, '1950-01-01', '1950-03-01'), played('ב', 40, '2015-01-01', '2026-09-01') },
		{}, '2026-07-16')
	contains(tile(module, 'period', 'כדורגל', '[[א]]'), 'הופעה אחת במכבי · <span class="dynasty-years">1950</span>',
		'single')
	contains(tile(module, 'period', 'כדורגל', '[[א]] ו[[ב]]', nil, true), '<span class="dynasty-years">מ-1950</span>',
		'active')
end)

check('a member who played before this season started is not active', function(module)
	sportReturns({ played('ב', 40, '2015-01-01', '2026-07-15') }, {}, '2026-07-16')
	contains(tile(module, 'period', 'כדורגל', '[[ב]]'), '2015–2026', 'ended')
end)

check('coaching widens the years but adds no games', function(module)
	sportReturns({ played('א', 100, '1960-01-01', '1970-01-01') }, { coached('א', '1955-01-01', '1980-01-01') })
	contains(tile(module, 'period', 'כדורגל', '[[א]]'), '100 הופעות במכבי · <span class="dynasty-years">1955–1980',
		'coach years')
end)

check('a family of coaches only shows no line but sorts before families without records', function(module)
	sportReturns({}, { coached('מאמן', '1990-01-01', '1995-01-01') })
	equals(tile(module, 'period', 'כדורגל', '[[מאמן]]'), '', 'no line')
	equals(tile(module, 'order', 'כדורגל', '[[מאמן]]', nil, true), tostring(1990 * 400 + 32 + 1), 'order')
	equals(tile(module, 'order', 'כדורגל', '[[אין רשומה]]', nil, true), '1000000', 'no records last')
end)

check('more games first, then the earlier family', function(module)
	sportReturns({ played('א', 100, '1960-01-01', '1970-01-01'), played('ב', 200, '1990-01-01', '1999-01-01'),
		played('ג', 100, '1950-06-15', '1960-01-01') })
	local a = tonumber(tile(module, 'order', 'כדורגל', '[[א]]'))
	local b = tonumber(tile(module, 'order', 'כדורגל', '[[ב]]', nil, true))
	local c = tonumber(tile(module, 'order', 'כדורגל', '[[ג]]', nil, true))
	equals(b < c, true, 'more games before fewer')
	equals(c < a, true, 'earlier family first on a tie')
	equals(a, -100 * 1000000 + 1960 * 400 + 32 + 1, 'value')
end)

check('the whole page asks each sport once', function(module)
	sportReturns({ played('א', 1, '1950-01-01', '1950-01-01') })
	tile(module, 'order', 'כדורגל', '[[א]]')
	for _ = 1, 4 do
		tile(module, 'order', 'כדורגל', '[[א]]', nil, true)
		tile(module, 'period', 'כדורגל', '[[א]]', nil, true)
	end
	equals(#stub.calls, 3, 'one round of queries')
end)

check('sports keep their own records', function(module)
	sportReturns({ played('משה', 10, '1950-01-01', '1951-01-01') })
	tile(module, 'period', 'כדורגל', '[[משה]]')
	sportReturns({})
	equals(tile(module, 'period', 'כדורסל', '[[כדורסל:משה]]', nil, true), '', 'no basketball record')
end)

check('handball has no records and asks nothing', function(module)
	equals(tile(module, 'period', 'כדוריד', '[[א]]'), '', 'no line')
	equals(tile(module, 'order', 'כדוריד', '[[א]]'), '1000000', 'page order')
	equals(#stub.calls, 0, 'no query')
end)

check('a missing or misspelled sport is an error', function(module)
	local ok, message = pcall(tile, module, 'period', 'כדורגלל', '[[א]]')
	equals(ok, false, 'misspelled')
	contains(message, 'unknown ענף', 'message')
	equals(pcall(tile, module, 'order', '', '[[א]]'), false, 'missing')
end)

check('a result at the row limit is an error', function(module)
	local rows = {}
	for i = 1, 5000 do
		rows[i] = played('p' .. i, 1, '1950-01-01', '1950-01-01')
	end
	stub.willReturn(rows)
	local ok, message = pcall(tile, module, 'period', 'כדורגל', '[[א]]')
	equals(ok, false, 'refused')
	contains(message, 'row limit', 'message')
	equals(stub.calls[1].options.limit, 5000, 'asks for the limit')
end)

check('a sport without seasons is an error', function(module)
	stub.willReturn({})
	stub.willReturn({})
	stub.willReturn({})
	equals(pcall(tile, module, 'period', 'כדורגל', '[[א]]'), false, 'refused')
end)

print(string.format('%d passed, %d failed', passed, failed))
if failed > 0 then
	os.exit(1)
end
