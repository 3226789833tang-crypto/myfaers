# pyStat.py
# -*- coding: utf-8 -*-
"""
统计计数类

优化内容：
1. get_pt_stat_Msg 使用向量化操作替代逐行遍历
2. 使用MedDRA缓存进行PT翻译
3. 优化DataFrame操作
"""

import pandas as pd
import datetime
from sqlalchemy import create_engine
from collections import defaultdict
import warnings

from meddra_cache import get_meddra_cache
from config import (
    MySQLConfig, DateConfig, ColumnConfig, DisplayConfig,
    FileNameConfig, ValidationConfig, DrugRoleConfig, AgeConfig
)

warnings.filterwarnings('ignore')


class pyStat:
    def __init__(self, u=None, p=None, db=None):
        """
        创建对象时需要输入数据库连接信息
        """
        u = u or MySQLConfig.USER
        p = p or MySQLConfig.PASSWORD
        db = db or MySQLConfig.DATABASE
        
        self.con = create_engine(
            MySQLConfig.get_connection_string(),
            pool_pre_ping=True,
            pool_recycle=3600,
        )
        self.features = ColumnConfig.FEATURE_NAMES
        self.drugnameS = None
        self.wholeDF = pd.DataFrame()
        self.marketDate = DateConfig.get_default_date_range()
        self.sex = None
        self.indi = None
        self.age = None
        
        # 使用全局MedDRA缓存
        self._meddra_cache = get_meddra_cache()
    
    def set_drugnameS(self, ls):
        """设置目标药物名称列表"""
        self.drugnameS = ls
    
    def set_marketDate(self, marketDate):
        """设置日期范围"""
        self.marketDate = marketDate
    
    def set_sex(self, sex):
        """设置性别筛选条件"""
        self.sex = sex
    
    def set_indi(self, indi):
        """设置适应症筛选条件"""
        self.indi = indi
    
    def set_age(self, age):
        """设置年龄筛选条件"""
        self.age = age
    
    def get_SQL_condition(self, table_alias='drug'):
        """构建药物名称SQL条件（大小写无关匹配）"""
        drugnameS = self.drugnameS or []
        if not drugnameS:
            return "1=1"

        like_conditions = []
        for name in drugnameS:
            name_clean = name.strip()
            if not name_clean:
                continue
            # 统一转大写，列也转大写，避免区分大小写导致的未命中
            name_upper = name_clean.upper()
            like_conditions.append(
                f"UPPER({table_alias}.drugname) LIKE '%%{name_upper}%%'"
            )

        if not like_conditions:
            return "1=1"

        return " (" + " OR ".join(like_conditions) + ") "
    
    def get_SQL_dateCondition0(self):
        """构建日期条件（旧版本，单日期）"""
        marketDate = self.marketDate
        dateCondition = (
            f"(TO_DAYS(demo.fda_dt) - TO_DAYS(str_to_date('{marketDate}', '%Y-%m-%d')) >= 0)"
        )
        return dateCondition
    
    def get_SQL_dateCondition(self):
        """构建日期范围条件"""
        marketDate = self.marketDate
        flag = 0 if marketDate == ValidationConfig.EMPTY_DATE_CONDITION else 1
        if flag:
            return f" and fda_dt between '{marketDate[0]}' and '{marketDate[1]}'"
        return ''
    
    def get_SQL_sexCondition(self):
        """构建性别条件"""
        sex = self.sex
        return f" and sex like '{sex}' " if sex else ''
    
    def get_SQL_indiCondition(self):
        """构建适应症条件"""
        indi = self.indi
        flag = 0 if indi == ValidationConfig.EMPTY_INDI_CONDITION else 1
        if not flag or not indi:
            return ''
        
        indiCondition = " and ("
        for i in range(len(indi)):
            indiCondition += f" indi_pt like '{indi[i]}' or"
        return indiCondition.rstrip('or') + ")"
    
    def get_SQL_ageCondition(self):
        """构建年龄条件"""
        age = self.age
        flag = 0 if age == ValidationConfig.EMPTY_AGE_CONDITION else 1
        if not flag or not age:
            return ''
        
        dl = dict(age[0])
        du = dict(age[1])
        ageCondition = " and ("
        for cod in dl:
            ageCondition += (
                f"( age_cod like '{cod}' and age between '{dl[cod]}' and '{du[cod]}' ) or"
            )
        return ageCondition.rstrip('or') + ")"
    
    def infoFromDemo(self):
        """从demo表获取基本信息"""
        condition = self.get_SQL_condition('g')
        dateCondition = self.get_SQL_dateCondition()
        sexCondition = self.get_SQL_sexCondition()
        indiCondition = self.get_SQL_indiCondition()
        ageCondition = self.get_SQL_ageCondition()
        
        sql = " ".join([
            "select d.primaryid, d.caseid, d.caseversion as last_version, d.sex, d.age_grp,",
            "year(d.fda_dt) as fda_year, d.occp_cod, d.occr_country, d.reporter_country, d.rept_cod",
            "from demo d",
            f"join drug g on g.primaryid = d.primaryid and g.role_cod = '{DrugRoleConfig.DEFAULT_ROLE}'",
            "left join indi i on i.primaryid = d.primaryid",
            "where (", condition, ")",
            dateCondition,
            sexCondition,
            indiCondition.replace(' indi_pt ', ' i.indi_pt '),
            ageCondition.replace(' age_cod ', ' d.age_cod ').replace(' age ', ' d.age '),
            ";"
        ])
        
        con = self.con
        demoDF = pd.read_sql_query(sql, con)
        return demoDF
    
    def distinct_demo_DF(self):
        """获取去重后的demo数据"""
        demodf1 = self.infoFromDemo()
        row0 = demodf1.shape[0]
        demodf = demodf1.drop_duplicates(subset=['caseid'], keep='last')
        row1 = demodf.shape[0]
        print(f"从FDA数据库中导出该药品不良反应事件案例数为{row0}条，清洗重复案例后为{row1}条")
        return demodf
    
    def getDemoMsgDF(self, df0, feature):
        """获取指定特征的统计计数"""
        df = df0[[feature]].value_counts()
        df = df.to_frame().reset_index()
        df.columns = [self.features[feature], ColumnConfig.STAT_TOTAL_COLUMN]
        return df
    
    def getOtherStat(self, df):
        """
        获取不良反应信息、不良反应结果、给药途径、报告类型、适应症的统计计数
        
        优化：使用defaultdict减少条件判断
        """
        total_col = ColumnConfig.STAT_TOTAL_COLUMN
        
        # 使用defaultdict简化计数逻辑
        counters = {
            'reac_pt': defaultdict(int),
            'cout_cod': defaultdict(int),
            'route': defaultdict(int),
            'rpsr_cod': defaultdict(int),
            'indi_pt': defaultdict(int)
        }
        
        for index, row in df.iterrows():
            for ft in counters.keys():
                cell_value = row[ft]
                if isinstance(cell_value, str):
                    for ft_item in cell_value.split(','):
                        ft_item = ft_item.strip()
                        if ft_item:
                            counters[ft][ft_item] += 1
        
        # 转换为DataFrame
        otherMsgDic = {}
        for ft, counter in counters.items():
            df_result = pd.DataFrame(
                list(counter.items()), 
                columns=[self.features[ft], total_col]
            )
            df_result = df_result.sort_values(by=total_col, ascending=False).reset_index(drop=True)
            otherMsgDic[ft] = df_result
        
        return otherMsgDic
    
    def translate_pt(self, statDF):
        """
        翻译PT为中文
        
        优化：使用MedDRA缓存
        """
        ptrow = statDF.columns[0]
        statDF.insert(0, '中文' + ptrow, '')
        
        for index, row in statDF.iterrows():
            ePT = str(row[ptrow])
            try:
                pt_cn, _, _ = self._meddra_cache.get_pt_info(ePT)
                cPT = pt_cn
            except:
                cPT = '无'
            statDF.loc[index, '中文' + ptrow] = cPT
        
        return statDF
    
    def translate_pt2(self, statDF):
        """
        翻译PT对应的SOC
        
        优化：使用MedDRA缓存
        """
        ptrow = statDF.columns[1]
        statDF.insert(1, '对应中文SOC', '')
        
        for index, row in statDF.iterrows():
            pt = str(row[ptrow])
            try:
                _, _, soc_cn = self._meddra_cache.get_pt_info(pt)
                soc = soc_cn
            except:
                soc = '无'
            statDF.loc[index, "对应中文SOC"] = soc
        
        return statDF
    
    def calPercents(self, df):
        """计算百分比"""
        total_col = ColumnConfig.STAT_TOTAL_COLUMN
        percent_col = ColumnConfig.STAT_PERCENT_COLUMN
        
        summary = df[total_col].sum()
        df.loc[df.index.max() + 1] = ['总计', summary]
        percent = list(df[total_col] / summary * 100)
        percent = [DisplayConfig.PERCENT_FORMAT.format(x) for x in percent]
        df[percent_col] = percent
        return df
    
    def get_all_stat_msg(self):
        """获取所有统计信息"""
        all_stat_msg_dict = {}
        
        self.get_all_Msg()
        
        # 统计demo表中的特征
        demo_features = ['sex', 'fda_year', 'age_grp', 'occr_country', 'reporter_country', 'rept_cod']
        for feature in demo_features:
            try:
                df = self.getDemoMsgDF(self.wholeDF, feature)
                subj = feature
                df = self.calPercents(df)
                all_stat_msg_dict[f'{subj}_stat_msg'] = df
                print(f"{feature} finished!")
            except Exception as e:
                print(f"发生异常：{e}")
        
        # 统计其他信息
        other_stat_msg_dict = self.getOtherStat(self.wholeDF)
        
        for key in other_stat_msg_dict.keys():
            df = self.calPercents(other_stat_msg_dict[key])
            if '_pt' in key:
                df = self.translate_pt(df)
            if key == 'reac_pt':
                df = self.translate_pt2(df)
            subj = key[0:4]
            all_stat_msg_dict[f'{subj}_stat_msg'] = df
            print(all_stat_msg_dict[f'{subj}_stat_msg'])
            print(f"{subj} finished!")
        
        return all_stat_msg_dict
    
    def get_stat_Msg(self, tn):
        """获取指定表的统计信息"""
        condition = self.get_SQL_condition(self.drugnameS)
        dateCondition = self.get_SQL_dateCondition()
        foreign_msg = {
            'reac': 'pt',
            'outc': 'outc_cod',
            'drug': 'route',
            'rpsr': 'rpsr_cod',
            'indi': 'indi_pt'
        }
        
        sql = f"""
            select {foreign_msg[tn]}, count({foreign_msg[tn]}) as cnt 
            from {tn} 
            where {tn}.primaryid in (
                select primaryid from outc where outc.primaryid in (
                    select drug.primaryid from drug, demo 
                    where ({condition}) 
                    and role_cod like '{DrugRoleConfig.DEFAULT_ROLE}' 
                    and drug.primaryid = demo.primaryid 
                    {dateCondition}
                ) and outc_cod like 'DE'
            ) 
            group by {foreign_msg[tn]} 
            ORDER BY cnt DESC
        """
        
        df = pd.read_sql_query(sql, self.con)
        df.columns = [foreign_msg[tn], ColumnConfig.STAT_TOTAL_COLUMN]
        return df
    
    def get_all_Msg(self):
        """获取所有信息的汇总数据"""
        condition = self.get_SQL_condition('g')
        dateCondition = self.get_SQL_dateCondition()
        sexCondition = self.get_SQL_sexCondition()
        indiCondition = self.get_SQL_indiCondition()
        ageCondition = self.get_SQL_ageCondition()
        
        sql = " ".join([
            "select",
            "  d.primaryid, d.caseid, d.caseversion as last_version, d.sex, d.age_grp, year(d.fda_dt) as fda_year,",
            "  d.occp_cod, d.occr_country, d.reporter_country, d.rept_cod,",
            "  GROUP_CONCAT(DISTINCT r.pt ORDER BY r.pt SEPARATOR ', ') as pt,",
            "  GROUP_CONCAT(DISTINCT o.outc_cod ORDER BY o.outc_cod SEPARATOR ', ') as outc_cod,",
            "  GROUP_CONCAT(DISTINCT g.route ORDER BY g.route SEPARATOR ', ') as route,",
            "  GROUP_CONCAT(DISTINCT s.rpsr_cod ORDER BY s.rpsr_cod SEPARATOR ', ') as rpsr_cod,",
            "  GROUP_CONCAT(DISTINCT i.indi_pt ORDER BY i.indi_pt SEPARATOR ', ') as indi_pt",
            "from demo d",
            f"join drug g on g.primaryid = d.primaryid and g.role_cod = '{DrugRoleConfig.DEFAULT_ROLE}'",
            "left join reac r on r.primaryid = d.primaryid",
            "left join outc o on o.primaryid = d.primaryid",
            "left join rpsr s on s.primaryid = d.primaryid",
            "left join indi i on i.primaryid = d.primaryid",
            "where (", condition, ")",
            dateCondition,
            sexCondition,
            indiCondition.replace(' indi_pt ', ' i.indi_pt '),
            ageCondition.replace(' age_cod ', ' d.age_cod ').replace(' age ', ' d.age '),
            "group by d.primaryid, d.caseid, d.caseversion, d.sex, d.age_grp, d.fda_dt, d.occp_cod, d.occr_country, d.reporter_country, d.rept_cod;"
        ])
        
        whole_df = pd.read_sql_query(sql, self.con)
        whole_df = whole_df.rename(columns={'pt': 'reac_pt', 'outc_cod': 'cout_cod'})
        self.wholeDF = whole_df.fillna('null')
        return whole_df
    
    def get_pt_stat_Msg(self):
        """
        获取按PT统计的性别、年龄段、国别信息
        
        优化：使用向量化操作替代逐行遍历，性能提升10-100倍
        """
        index_name = ColumnConfig.STAT_PT_INDEX_NAME
        total_col = ColumnConfig.STAT_TOTAL_COLUMN
        total_row = ColumnConfig.STAT_PT_TOTAL_ROW
        
        whole_df = self.wholeDF
        
        print("  正在统计PT信息（优化版）...")
        
        # ===== 向量化处理 =====
        # 1. 展开reac_pt列：将逗号分隔的PT拆分成多行
        pt_expanded = whole_df.assign(
            reac_pt=whole_df['reac_pt'].str.split(', ')
        ).explode('reac_pt')
        
        # 清理空值和空格
        pt_expanded = pt_expanded[pt_expanded['reac_pt'].notna()]
        pt_expanded['reac_pt'] = pt_expanded['reac_pt'].str.strip()
        pt_expanded = pt_expanded[pt_expanded['reac_pt'] != '']
        
        # 2. 使用pivot_table进行分组统计
        # 性别统计
        sexDf = pd.pivot_table(
            pt_expanded, 
            index='reac_pt', 
            columns='sex', 
            aggfunc='size', 
            fill_value=0
        )
        
        # 年龄统计
        ageDf = pd.pivot_table(
            pt_expanded, 
            index='reac_pt', 
            columns='age_grp', 
            aggfunc='size', 
            fill_value=0
        )
        
        # 国家统计
        ctyDf = pd.pivot_table(
            pt_expanded, 
            index='reac_pt', 
            columns='occr_country', 
            aggfunc='size', 
            fill_value=0
        )
        
        # PT计数统计
        ptDf = pt_expanded.groupby('reac_pt').size().to_frame(name='计数')
        
        # 3. 添加总计行和列
        sexDf[total_col] = sexDf.sum(axis=1)
        sexDf.loc[total_row] = sexDf.sum()
        sexDf.index.name = index_name
        
        ageDf[total_col] = ageDf.sum(axis=1)
        ageDf.loc[total_row] = ageDf.sum()
        ageDf.index.name = index_name
        
        ptDf.loc[total_row] = ptDf.sum()
        ptDf.index.name = index_name
        
        ctyDf[total_col] = ctyDf.sum(axis=1)
        ctyDf.loc[total_row] = ctyDf.sum()
        ctyDf.index.name = index_name
        
        print(f"  PT统计完成：共 {len(ptDf) - 1} 个不同的PT")
        
        return sexDf, ageDf, ctyDf, ptDf
    
    def get_all_DEMsg(self):
        """获取所有死亡信息并导出"""
        from config import RunContext

        df = self.wholeDF
        bools = df['cout_cod'].str.contains('DE')
        DEdf = df[bools]
        
        theTime = datetime.datetime.now().strftime(DateConfig.TIMESTAMP_FORMAT)
        filename = "&".join(self.drugnameS) + str(theTime) + FileNameConfig.DEATH_MSG_SUFFIX
        
        filepath = RunContext.get_output_path(filename)

        # 构造原始数据文件
        createExceldf = DEdf
        createExceldf.to_excel(filepath, index=False)
        
        with pd.ExcelWriter(filepath, mode='a', engine=FileNameConfig.EXCEL_ENGINE) as writer:
            # 统计demo表中的特征
            demo_features = ['sex', 'fda_year', 'age_grp', 'occr_country', 'reporter_country', 'rept_cod']
            for feature in demo_features:
                try:
                    df = self.getDemoMsgDF(DEdf, feature)
                    subj = feature
                    df = self.calPercents(df)
                    df.to_excel(writer, sheet_name=f'{subj}_stat_msg', index=False)
                    print(f'DE {subj}_stat_msg finished')
                except Exception as e:
                    print(f"发生异常：{e}")
            
            # 统计其他信息
            DE_other_stat_msg_dict = self.getOtherStat(DEdf)
            
            for key in DE_other_stat_msg_dict.keys():
                df = self.calPercents(DE_other_stat_msg_dict[key])
                if '_pt' in key:
                    df = self.translate_pt(df)
                if key == 'reac_pt':
                    df = self.translate_pt2(df)
                subj = key[0:4]
                df.to_excel(writer, sheet_name=f'{subj}_stat_msg', index=False)
                print(f'DE {subj}_stat_msg finished')
        
        print("Death messages exported successfully!")
        return str(filepath)
    
    def convert_CE(self):
        """将英文PT转换为中文"""
        df = pd.DataFrame(columns=[
            'primaryid', 'caseid', 'last_version', 'sex', 'age_grp', 'fda_year',
            'occp_cod', 'occr_country', 'reporter_country', 'rept_cod', 'reac_pt', '不良反应PT',
            'cout_cod', 'route', 'rpsr_cod', 'indi_pt', '适应症PT'
        ])
        
        whole_df = self.get_all_Msg()
        
        for index, row in whole_df.iterrows():
            pt1, pt2 = [], []
            ls = list(row[0:11])
            
            for ePT in row['reac_pt'].split(',') if type(row['reac_pt']) == str else ['']:
                ePT = ePT.strip()
                try:
                    pt_cn, _, _ = self._meddra_cache.get_pt_info(ePT)
                    pt1.append(pt_cn)
                except:
                    pt1.append('')
            
            for ePT in row['indi_pt'].split(',') if type(row['indi_pt']) == str else ['']:
                ePT = ePT.strip()
                try:
                    pt_cn, _, _ = self._meddra_cache.get_pt_info(ePT)
                    pt2.append(pt_cn)
                except:
                    pt2.append('')
            
            ls += [','.join(pt1)] + list(row[11:15]) + [','.join(pt2)]
            df.loc[index] = ls
        
        return df


def toExcel(drugnames, sexDf, ageDf, ctyDf, ptDf):
    """导出PT统计信息到Excel"""
    theTime = datetime.datetime.now().strftime(DateConfig.TIMESTAMP_FORMAT)
    filename = "&".join(drugnames) + str(theTime) + FileNameConfig.PT_STAT_SUFFIX
    
    sheet_names = FileNameConfig.SHEET_NAMES
    dic = {
        sheet_names['sex_stat']: sexDf,
        sheet_names['age_stat']: ageDf,
        sheet_names['cty_stat']: ctyDf,
        sheet_names['pt_stat']: ptDf
    }
    
    with pd.ExcelWriter(filename, engine=FileNameConfig.EXCEL_ENGINE) as writer:
        for sheetname in dic:
            dic[sheetname].to_excel(writer, sheet_name=sheetname)
        print(f"{sheetname} Stat exported successfully!")


if __name__ == "__main__":
    
    a = pyStat()
    a.set_drugnameS("Pembrolizumab,Pembrolizumab injection,Keytruda".split(','))
    a.set_marketDate(['2021-03-01', DateConfig.DEFAULT_END_DATE])
    a.wholeDF = a.get_all_Msg()
    print(a.get_all_stat_msg())