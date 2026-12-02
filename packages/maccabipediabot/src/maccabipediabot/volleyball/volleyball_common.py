TEAM_NAMES_REPLACER = {"מכבי יעדים תל אביב": "מכבי תל אביב",
                       'הפועל "גליל" מטה אשר עכו': 'הפועל מטה אשר/עכו',
                       'הפועל "גליל" מטה אשר': 'הפועל מטה אשר',
                       'הפועל יואב כפר סבא': 'הפועל כפר סבא',
                       'הפועל המעפיל/מנשה/עמק-חפר': 'הפועל המעפיל/מנשה/עמק חפר',
                       'הפועל SVA רחובות': 'הפועל רחובות',
                       'מכבי SVA רחובות': 'מכבי רחובות',
                       'הפועל אריות ירושלים': 'הפועל ירושלים'
                       }

# Box scores on IVA DataProject (iva_dataproject.py): competition on the wiki -> (ID, PID)
# from CompetitionMatches.aspx?ID=<ID>&PID=<PID>. Both change every season.
IVA_DATAPROJECT_SEASON = '2026/27'
IVA_DATAPROJECT_COMPETITIONS = {
    'ליגת העל': (50, 60),
}
# Where learn_iva_names.py pairs IVA's English names with hand-filled wiki pages:
# (wiki season, ID, PID). Past seasons teach the names of opponents not met yet this season.
IVA_DATAPROJECT_LEARN_FROM = [
    ('2026/27', 50, 60),  # men's league
    ('2025/26', 44, 47),  # men's league, regular season
    ('2025/26', 44, 56),  # men's league, later phase
]

STADIUMS_NAMES = {
    'מרכז הרב ספורט ת-א': 'הדר יוסף'
}
