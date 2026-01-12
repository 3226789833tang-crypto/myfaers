# -*- coding: utf-8 -*-
"""
封装对SQLite数据库（存储MedDRA医学术语词典）的操作
"""

import sqlite3
from config import SQLiteConfig, MedDRAConfig


class SqliteDB:
    def __init__(self, DBname=None):
        """
        初始化SQLite数据库连接
        
        Parameters
        ----------
        DBname : str, optional
            数据库文件名，默认使用配置文件中的MedDRA数据库
        """
        if DBname is None:
            db_path = str(SQLiteConfig.get_db_path())
        else:
            db_path = DBname
        
        self.conn = sqlite3.connect(db_path)
    
    def createTable(self, tableName, Tableinfo):
        """创建表"""
        conn = self.conn
        c = conn.cursor()
        sql = f"CREATE TABLE {tableName} ({','.join(Tableinfo)});"
        c.execute(sql)
        c.close()
        conn.commit()
        print("Table created successfully")
    
    def insertLine(self, tableName, insertInfo):
        """插入一行数据"""
        conn = self.conn
        c = conn.cursor()
        sql = f"INSERT INTO {tableName} VALUES ({','.join(insertInfo)})"
        c.execute(sql)
        c.close()
        conn.commit()
    
    def selectData(self, tableName, colName="*", info="*"):
        """查询数据"""
        conn = self.conn
        c = conn.cursor()
        if info == "*" and colName == "*":
            sql = f"SELECT * FROM {tableName}"
        else:
            sql = f"SELECT * FROM {tableName} WHERE {colName}={info}"
        try:
            cur = c.execute(sql)
            rs = cur.fetchone()
        except:
            sql = input("Please input the sql again")
            cur = c.execute(sql)
            rs = cur.fetchone()
        c.close()
        conn.commit()
        return rs
    
    def closeDB(self):
        """关闭数据库连接"""
        self.conn.close()
    
    def dropTable(self, tableName):
        """删除表"""
        conn = self.conn
        c = conn.cursor()
        sql = f"DROP TABLE {tableName}"
        c.execute(sql)
        c.close()
        conn.commit()
        print("Table dropped successfully")
    
    def selectData2(self, sql):
        """执行自定义SQL查询"""
        conn = self.conn
        c = conn.cursor()
        cur = c.execute(sql)
        rs = cur.fetchone()
        c.close()
        conn.commit()
        return rs


if __name__ == "__main__":
    db = SqliteDB()  # 使用默认配置
    rs = db.selectData2("SELECT * FROM ptE LIMIT 1")
    print(rs)