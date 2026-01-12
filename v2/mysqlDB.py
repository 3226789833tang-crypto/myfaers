# -*- coding: utf-8 -*-
#封装对 Mysql 数据库（存储FAERS数据）的基本操作。
"""
Created on Thu Apr 14 14:11:46 2022

@author: mhy  
"""

import pymysql
from config import MySQLConfig

#数据库连接
class MysqlDB:
    def __init__(self, dbName=None, usr=None, psw=None, host=None, port=None):
        """
        初始化MySQL数据库连接
        
        Parameters
        ----------
        dbName : str, optional
            数据库名称，默认使用配置文件中的值
        usr : str, optional
            用户名，默认使用配置文件中的值
        psw : str, optional
            密码，默认使用配置文件中的值
        host : str, optional
            主机地址，默认使用配置文件中的值
        port : int, optional
            端口号，默认使用配置文件中的值
        """
        self.conn = pymysql.connect(
            host=host or MySQLConfig.HOST,
            port=port or MySQLConfig.PORT,
            user=usr or MySQLConfig.USER,
            password=psw or MySQLConfig.PASSWORD,
            database=dbName or MySQLConfig.DATABASE
        )
    
    def close(self):
        """关闭数据库连接"""
        self.conn.close()
    
    def executeSQL(self, sql):
        """执行查询语句并返回结果"""
        cursor = self.conn.cursor()
        try:
            cursor.execute(sql)
            result = cursor.fetchall()
            return result
        except Exception as e:
            print(f"数据查询时发生异常：{e}")
            return None
    
    def create_drugview(self, sql):
        """执行创建视图的SQL语句"""
        cursor = self.conn.cursor()
        cursor.execute(sql)
        self.conn.commit()
        
        
            
    