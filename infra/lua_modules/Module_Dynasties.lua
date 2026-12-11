--[=[
Module:Dynasties - the numbers line and the order of each family tile on שושלות מכביסטיות.

Wiki page: Module:Dynasties

Each tile ({{שושלת}}) names its people and its sport; this module counts their games for
Maccabi from the game records at render time, so the numbers never need a bot edit:

    {{#invoke:Dynasties|period|ענף={{{ענף|}}}|אנשים={{{אנשים|}}}|ללא דף={{{ללא דף|}}}}}
    {{#invoke:Dynasties|order|ענף={{{ענף|}}}|אנשים={{{אנשים|}}}|ללא דף={{{ללא דף|}}}}}

`period` gives "555 הופעות במכבי · 1973–2006" (or "· מ-1985" while a member still plays this
season); `order` gives the tile's CSS order inside its grid: most games first, ties by the
earlier family, families with no records last in the page's own order.

The first call for a sport runs ONE player query, ONE coach query and ONE season query for the
whole sport and stores each person's record in a page variable; every later tile reads the
variables. Three queries a sport, whatever the number of tiles (as Module:SeasonTrophies does).

The family's people are its link targets (without the כדורסל:/כדורעף: namespace) plus the
comma-separated names in |ללא דף= - people shown without a link because they have no page,
spelled as the game records spell them. Coaching games are not counted (Trello #658), but a
coach's first and last game do widen the family's years, as for a player.
]=]

local p = {}

--- Per sport: the player query (games, first and last date per person) and the games table,
-- which holds the coach and the season. A sport mapped to false has no game records here:
-- its tiles show no numbers and keep the page's order.
local SPORTS = {
	['כדורגל'] = {
		players = { tables = 'Games_Events', name = 'PlayerName', page = '_pageName', date = 'Date',
			where = 'Team=1 AND EventType IN (1,5)' },
		games = 'Football_Games',
	},
	['כדורסל'] = {
		players = { tables = 'Basketball_Player_Game_Events_Summary=E, Basketball_Games=G',
			join = 'E._pageName=G._pageName', name = 'E.PlayerName', page = 'E._pageName',
			date = 'G.Date', where = 'E.Team=1 AND E.IsPlayed=1' },
		games = 'Basketball_Games',
	},
	['כדורעף'] = {
		players = { tables = 'Volleyball_Players_Game_Events=E, Volleyball_Games=G',
			join = 'E._pageName=G._pageName', name = 'E.PlayerName', page = 'E._pageName',
			date = 'G.Date', where = 'E.Team=1 AND E.IsPlayed=1' },
		games = 'Volleyball_Games',
	},
	['כדוריד'] = false,
}

-- Cargo truncates in silence at the limit; football has ~900 players. A result that reached
-- the limit is an error, never a short answer.
local ROW_LIMIT = 5000

-- A tile's order is -games * DAY_SPAN + the day key of its first game (under DAY_SPAN), so
-- families with no records sort after every family with records, even one with 0 games played.
local DAY_SPAN = 1000000
local NO_RECORDS_ORDER = DAY_SPAN
-- Browsers hold CSS order in 32 bits.
local LOWEST_ORDER = -2147483647

local NAMESPACE_PREFIX = { 'כדורסל', 'כדורעף' }

local function trim(value)
	return mw.text.trim(value or '')
end

local function variable(sport, key)
	return 'Dynasties|' .. sport .. '|' .. key
end

local function store(frame, name, value)
	frame:callParserFunction('#vardefine', { name, value })
end

local function stored(frame, name)
	return frame:callParserFunction('#var', { name })
end

local function query(tables, fields, options)
	options.limit = ROW_LIMIT
	local rows = mw.ext.cargo.query(tables, fields, options)
	if #rows >= ROW_LIMIT then
		error('Dynasties: ' .. tables .. ' reached the row limit of ' .. ROW_LIMIT
			.. ' - the numbers would be cut', 0)
	end
	return rows
end

--- Every person's games and first/last date in this sport, and the season start, into variables.
local function prime(frame, sport, declaration)
	local players = declaration.players
	local records = {}
	for _, row in ipairs(query(players.tables,
			players.name .. '=name, MIN(' .. players.date .. ')=first, MAX(' .. players.date
				.. ')=last, COUNT(DISTINCT ' .. players.page .. ')=games',
			{ join = players.join, where = players.where, groupBy = players.name })) do
		-- Cargo gives NULL as nil: an event row with no player name, or a game with no date.
		if row.name ~= nil and row.first ~= nil then
			records[row.name] = { games = tonumber(row.games), first = row.first, last = row.last }
		end
	end
	for _, row in ipairs(query(declaration.games, 'CoachMaccabi=name, MIN(Date)=first, MAX(Date)=last',
			{ where = 'CoachMaccabi <> ""', groupBy = 'CoachMaccabi' })) do
		if row.name ~= nil and row.first ~= nil then
			local record = records[row.name]
			if record == nil then
				records[row.name] = { games = 0, first = row.first, last = row.last }
			else
				if row.first < record.first then record.first = row.first end
				if row.last > record.last then record.last = row.last end
			end
		end
	end
	for name, record in pairs(records) do
		store(frame, variable(sport, 'person|' .. name), record.games .. '|' .. record.first .. '|' .. record.last)
	end
	-- Whoever played since the first game of the latest season is still active. Each sport
	-- starts its season at another time, and between seasons the last one still counts.
	local latest = query(declaration.games, 'Season=season, MIN(Date)=start',
		{ where = 'Season <> ""', groupBy = 'Season', orderBy = 'Season DESC' })[1]
	if latest == nil then
		error('Dynasties: no ' .. sport .. ' seasons in ' .. declaration.games, 0)
	end
	store(frame, variable(sport, 'season start'), latest.start)
end

--- The record names of a tile's people: link targets without the sport namespace, plus |ללא דף=.
local function members(people, unlinked)
	local names, seen = {}, {}
	local function add(name)
		name = trim(name)
		if name ~= '' and not seen[name] then
			seen[name] = true
			names[#names + 1] = name
		end
	end
	for target in people:gmatch('%[%[([^%]|]+)') do
		target = trim(target)
		for _, namespace in ipairs(NAMESPACE_PREFIX) do
			local prefix = namespace .. ':'
			if target:sub(1, #prefix) == prefix then
				target = target:sub(#prefix + 1)
			end
		end
		add(target)
	end
	for _, name in ipairs(mw.text.split(unlinked, ',')) do
		add(name)
	end
	return names
end

--- The family's games, first and last date and whether it is active; nil without any record.
local function family(frame)
	local sport = trim(frame.args['ענף'])
	local declaration = SPORTS[sport]
	if declaration == nil then
		error('Dynasties: unknown ענף "' .. sport .. '" (כדורגל, כדורסל, כדורעף, כדוריד)', 0)
	end
	if declaration == false then
		return nil
	end
	local marker = variable(sport, 'primed')
	if stored(frame, marker) == '' then
		prime(frame, sport, declaration)
		store(frame, marker, '1')
	end
	local seasonStart = stored(frame, variable(sport, 'season start'))
	local numbers
	for _, name in ipairs(members(trim(frame.args['אנשים']), trim(frame.args['ללא דף']))) do
		local record = stored(frame, variable(sport, 'person|' .. name))
		if record ~= '' then
			local games, first, last = record:match('^(%d+)|([^|]+)|([^|]+)$')
			games = tonumber(games)
			if numbers == nil then
				numbers = { games = games, first = first, last = last, active = last >= seasonStart }
			else
				numbers.games = numbers.games + games
				if first < numbers.first then numbers.first = first end
				if last > numbers.last then numbers.last = last end
				if last >= seasonStart then numbers.active = true end
			end
		end
	end
	return numbers
end

local function year(date)
	return date:sub(1, 4)
end

--- "555 הופעות במכבי · 1973–2006"; '' for a family without games played.
function p.period(frame)
	local numbers = family(frame)
	if numbers == nil then
		return ''
	end
	if numbers.games == 0 then
		return ''
	end
	local measure = numbers.games .. ' הופעות'
	if numbers.games == 1 then
		measure = 'הופעה אחת'
	end
	local years
	if numbers.active then
		years = 'מ-' .. year(numbers.first)
	elseif year(numbers.first) == year(numbers.last) then
		years = year(numbers.first)
	else
		years = year(numbers.first) .. '–' .. year(numbers.last)
	end
	return '<div class="dynasty-period">' .. measure .. ' במכבי · <span class="dynasty-years">'
		.. years .. '</span></div>'
end

--- The tile's CSS order in its grid: most games first, then the earlier family; no records last.
function p.order(frame)
	local numbers = family(frame)
	if numbers == nil then
		return tostring(NO_RECORDS_ORDER)
	end
	local y, m, d = numbers.first:match('^(%d%d%d%d)-(%d%d)-(%d%d)')
	if y == nil then
		error('Dynasties: a first game without a date: "' .. numbers.first .. '"', 0)
	end
	local order = -numbers.games * DAY_SPAN + tonumber(y) * 400 + tonumber(m) * 32 + tonumber(d)
	if order < LOWEST_ORDER then
		-- Far past any family today; a script error on the page would be worse than a tie.
		order = LOWEST_ORDER
	end
	return tostring(order)
end

return p
