# -*- coding: utf-8 -*-
"""
Created on Tue Mar 29 11:04:26 2022

@author: HP

可实现导出若干种药物名称对应的不良反应事件统计信息
"""

import pandas as pd
import time
import datetime
from sqlalchemy import create_engine, text
import warnings

import pyStat
from config import (
    MySQLConfig, DateConfig, ColumnConfig, FileNameConfig, LogConfig,
    RunContext  # 新增导入
)

warnings.filterwarnings("ignore")

# 使用配置创建数据库连接
con = create_engine(
    MySQLConfig.get_connection_string(),
    pool_pre_ping=True,
    pool_recycle=3600,
)

features = ColumnConfig.FEATURE_NAMES


def get_drug_list():
    """获取数据库中所有药物列表及其计数"""
    sql1 = "select drugname, count(*) as cnt from DRUG where role_cod = 'PS' group by drugname order by cnt desc;"
    df = pd.read_sql_query(sql1, con)
    return df


def PTtoExcel(drugnames, sexDf, ageDf, ctyDf, ptDf):
    """导出PT统计信息到Excel"""
    theTime = datetime.datetime.now().strftime(DateConfig.TIMESTAMP_FORMAT)
    filename = "&".join(drugnames) + str(theTime) + FileNameConfig.PT_STAT_SUFFIX
    
    # 使用RunContext获取输出路径
    filepath = RunContext.get_output_path(filename)
    
    sheet_names = FileNameConfig.SHEET_NAMES
    dic = {
        sheet_names['sex_stat']: sexDf,
        sheet_names['age_stat']: ageDf,
        sheet_names['cty_stat']: ctyDf,
        sheet_names['pt_stat']: ptDf
    }
    
    with pd.ExcelWriter(filepath, engine=FileNameConfig.EXCEL_ENGINE) as writer:
        for sheetname in dic:
            dic[sheetname].to_excel(writer, sheet_name=sheetname)
        print(f"{sheetname} Stat exported successfully!")
    
    print(f"PT统计信息导出成功！文件名为：{filepath}")
    return str(filepath)


def StatsIntoExcel(drugnameS, marketDate, sex=None, indi=None, age=None):
    """将所有统计信息导出到Excel文件"""
    timeNow = time.strftime(DateConfig.TIMESTAMP_FORMAT_FULL, time.localtime())
    drugnames = '&'.join(drugnameS)
    
    # 基本统计文件
    stat_filename = f"{drugnames}_stat_msg_{timeNow}.xlsx"
    filepath_stat = RunContext.get_output_path(stat_filename)
    
    # 创建pyStat对象并设置参数
    apyStat = pyStat.pyStat()
    apyStat.set_drugnameS(drugnameS)
    
    if marketDate:
        apyStat.set_marketDate(marketDate)
    if sex:
        apyStat.set_sex(sex)
    if indi:
        apyStat.set_indi(indi)
    if age:
        apyStat.set_age(age)
    
    # 导出基本统计信息
    with pd.ExcelWriter(filepath_stat, mode='w', engine=FileNameConfig.EXCEL_ENGINE) as writer:
        all_stat_msg_dict = apyStat.get_all_stat_msg()
        for sheetname in list(all_stat_msg_dict.keys()):
            all_stat_msg_dict[sheetname].to_excel(writer, sheet_name=sheetname, index=False)
            print(f"{sheetname} Stat exported successfully!")
    
    # 导出所有信息汇总
    all_filename = f"{drugnames}_all_msg_{timeNow}.xlsx"
    filepath_all = RunContext.get_output_path(all_filename)
    
    with pd.ExcelWriter(filepath_all, mode='w', engine=FileNameConfig.EXCEL_ENGINE) as writer:
        if marketDate:
            apyStat.set_marketDate(marketDate)
        if sex:
            apyStat.set_sex(sex)
        if indi:
            apyStat.set_indi(indi)
        if age:
            apyStat.set_age(age)
        
        all_msg = apyStat.get_all_Msg()
        all_msg.to_excel(writer, index=False)
    
    print("基本信息统计计数导出成功！文件名为：")
    print(filepath_stat)
    
    # 导出死亡信息（需要修改pyStat中的方法，暂时保持原样）
    print("Start to export Death messages:")
    DEfilename = apyStat.get_all_DEMsg()
    print(f"死亡信息文件名为：{DEfilename}")
    
    # 根据PT统计性别、年龄段、国别信息
    print("Start export by PT……")
    sexDf, ageDf, ctyDf, ptDf = apyStat.get_pt_stat_Msg()
    filenamePT = PTtoExcel(drugnameS, sexDf, ageDf, ctyDf, ptDf)
    print("Exported by PT successfully!!")
    
    drugnames = '&'.join(drugnameS)
    print(f"{drugnames} Finished!")
    
    return filenamePT


if __name__ == "__main__":
    
    drugnameS = input("请输入目标药物名称（以英文逗号分隔）：").split(',')
    
    # 初始化输出目录
    RunContext.init(drugnameS)
    
    start_date = input("请输入起始日期，如：2019-01-01，如不需要请直接输入回车：")
    end_date = input("请输入结束日期，如：2022-12-31，如不需要请直接输入回车：")
    
    if start_date or end_date:
        if not start_date:
            start_date = DateConfig.DEFAULT_START_DATE
        if not end_date:
            end_date = DateConfig.DEFAULT_END_DATE
        marketDate = [start_date, end_date]
    else:
        marketDate = DateConfig.get_default_date_range()
    
    try:
        drugnames = '+'.join(drugnameS)
        print(f"{drugnames} start to export...")
        
        StatsIntoExcel(drugnameS, marketDate)
        
        drugnames = '&'.join(drugnameS)
        print(f"{drugnames} Finished!")
        
    except Exception as e:
        print(e)
        print('未检测到药物名称输入')