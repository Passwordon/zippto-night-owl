import duckdb
con = duckdb.connect()
sql = open('zippto.sql').read()
for st in duckdb.extract_statements(sql):
    r = con.execute(st)
    if st.type.name == 'SELECT':
        print(r.df().to_string(index=False), '\n')
