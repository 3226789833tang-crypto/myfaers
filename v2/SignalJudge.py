# -*- coding: utf-8 -*-
"""
Created on Thu Apr 14 20:54:53 2022

@author: mhy

improved by jinlongtang

优化内容：
1. MedDRA连接池 - 避免每次查询都重新连接SQLite数据库
2. PT信息缓存 - 同一个PT的中文名/SOC信息只查询一次，四种信号复用
3. 移除xlwt依赖 - 统一使用pandas处理Excel
4. 添加进度显示
"""

# 协调整个流程：获取PT列表 -> 计算abcd -> 运行算法 -> 生成结果文件

import pandas as pd
import datetime
import warnings
import os

from mysqlDB import MysqlDB
from algorithm import Algorithm
from sqliteDB import SqliteDB
from statistics1 import Statistics
from config import RunContext
import fda_stat

warnings.filterwarnings("ignore")


class MedDRACache:
    """
    MedDRA数据库查询缓存管理器
    
    解决问题：
    1. 每次查询都重新连接SQLite数据库 -> 单例连接复用
    2. 相同PT重复查询 -> 字典缓存
    """
    
    _instance = None
    _db = None
    
    def __new__(cls, db_name="Meddra26.0.db"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_name="Meddra26.0.db"):
        if self._initialized:
            return
        self._initialized = True
        self._db_name = db_name
        self._db = None
        self._cache = {}  # PT信息缓存: {pt: (PTcn, SOC, SOCcn)}
        self._connect()
    
    def _connect(self):
        """建立数据库连接"""
        try:
            self._db = SqliteDB(self._db_name)
        except Exception as e:
            print(f"MedDRA数据库连接失败: {e}")
            self._db = None
    
    def _ensure_connection(self):
        """确保连接有效"""
        if self._db is None:
            self._connect()
    
    def execute_query(self, sql):
        """执行查询并返回结果"""
        self._ensure_connection()
        if self._db is None:
            return None
        try:
            rs = self._db.selectData2(sql)
            return rs
        except Exception:
            return None
    
    def get_pt_info(self, pt):
        """
        获取PT的中文名、SOC英文名、SOC中文名
        
        优化：缓存查询结果，避免重复查询
        
        Parameters
        ----------
        pt : str
            PT英文名称
            
        Returns
        -------
        tuple
            (PT中文名, SOC英文名, SOC中文名)
        """
        # 检查缓存
        if pt in self._cache:
            return self._cache[pt]
        
        # 处理引号
        quote = '"' if "'" in pt else "'"
        
        # 查询PT中文名
        PTcn = self._query_pt_cn(pt, quote)
        
        # 如果PT查不到，尝试通过LLT查询
        original_pt = pt
        if PTcn == '查询不到':
            llt_pt = self._query_pt_from_llt(pt, quote)
            if llt_pt:
                pt = llt_pt
                quote = '"' if "'" in pt else "'"
                PTcn = self._query_pt_cn(pt, quote)
        
        # 查询SOC英文名
        SOC = self._query_soc_en(pt, quote)
        
        # 查询SOC中文名
        SOCcn = self._query_soc_cn(SOC) if SOC != '查询不到' else '查询不到'
        
        # 替换逗号（与原代码保持一致）
        if ',' in PTcn:
            PTcn = PTcn.replace(',', '，')
        if ',' in SOC:
            SOC = SOC.replace(',', '，')
        if ',' in SOCcn:
            SOCcn = SOCcn.replace(',', '，')
        
        # 存入缓存（使用原始PT作为key）
        result = (PTcn, SOC, SOCcn)
        self._cache[original_pt] = result
        
        return result
    
    def _query_pt_cn(self, pt, quote):
        """查询PT中文名"""
        sql = f"select pt_name from pt where pt_code like (select pt_code from ptE where pt_name like {quote}{pt}{quote})"
        rs = self.execute_query(sql)
        return str(rs[0]) if rs else '查询不到'
    
    def _query_soc_en(self, pt, quote):
        """查询SOC英文名"""
        sql = f"select soc_name from socE where soc_code like (select soc_code from ptE where pt_name like {quote}{pt}{quote})"
        rs = self.execute_query(sql)
        return str(rs[0]) if rs else '查询不到'
    
    def _query_soc_cn(self, soc_en):
        """查询SOC中文名"""
        sql = f"select soc_name from soc where soc_code like (select soc_code from socE where soc_name like '{soc_en}')"
        rs = self.execute_query(sql)
        return str(rs[0]) if rs else '查询不到'
    
    def _query_pt_from_llt(self, llt, quote):
        """通过LLT查询PT"""
        sql = f"select pt_name from ptE where pt_code like (select pt_code from lltE where llt_name like {quote}{llt}{quote})"
        rs = self.execute_query(sql)
        return str(rs[0]) if rs else None
    
    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()
    
    def get_cache_stats(self):
        """获取缓存统计信息"""
        return {
            "cached_items": len(self._cache),
        }
    
    def close(self):
        """关闭数据库连接"""
        if self._db:
            try:
                self._db.closeDB()
            except:
                pass
            self._db = None


# 全局MedDRA缓存实例
_meddra_cache = None


def get_meddra_cache(db_name="Meddra26.0.db"):
    """获取全局MedDRA缓存实例"""
    global _meddra_cache
    if _meddra_cache is None:
        _meddra_cache = MedDRACache(db_name)
    return _meddra_cache


class SignalJudge:
    def __init__(self, dbName, file, tarDrugs, marketDate=['0001-01-01', '9999-01-01'], sex=None, indi=None, age=None):
        self.tarDrug = tarDrugs
        self.dbName = dbName
        self.db = MysqlDB(self.dbName)
        self.stat = Statistics(self.db, file, marketDate, sex, indi, age)
        self.file = file
        self.ptInfo = self.stat.ptInfoGet2()
        self.colName = 'PT中文,SOC,SOC中文,a,b,c,d,ROR值,ROR95%下限,ROR95%上限,log2ROR,ROR信号是否生成,PRR值,卡方值,PRR信号是否生成,IC-2SD,BCPNN信号是否生成,Q值,Q95%下限,Q95%上限,Yule\'s Q信号是否生成,泊松概率,泊松概率信号是否生成,卡方值,卡方信号是否生成,六种信号是否均生成'.split(',')
        self.colName_sex = 'PT中文,SOC,SOC中文,女性患者PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的性别'.split(',')
        self.colName_age = 'PT中文,SOC,SOC中文,目标年龄PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的年龄群体'.split(',')
        self.colName_reg = 'PT中文,SOC,SOC中文,目标地区PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的地区'.split(',')
        
        ptsigDf = pd.DataFrame(columns=self.colName)
        ptsigDf.index.name = '目标pt'
        sexsigDf = pd.DataFrame(columns=self.colName_sex)
        sexsigDf.index.name = '目标pt'
        agesigDf = pd.DataFrame(columns=self.colName_age)
        agesigDf.index.name = '目标pt'
        ctysigDf = pd.DataFrame(columns=self.colName_reg)
        ctysigDf.index.name = '目标pt'
        
        self.ptsigDf = ptsigDf
        self.sexsigDf = sexsigDf
        self.agesigDf = agesigDf
        self.ctysigDf = ctysigDf
        self.marketDate = marketDate
        self.sex = sex
        self.indi = indi
        self.age = age
        
        # ===== P0优化：使用全局MedDRA缓存 =====
        self._meddra_cache = get_meddra_cache()
        
        # ===== P0优化：本地PT信息缓存（用于同一PT的四种信号复用）=====
        self._pt_info_cache = {}

    def combineStat(self):
        """联合用药统计"""
        print("联合用药统计开始...")
        ISOTIMEFORMAT = '%m%d%H%M'
        theTime = datetime.datetime.now().strftime(ISOTIMEFORMAT)
        filename = "&".join(self.tarDrug) + str(theTime) + "联合用药统计.xlsx"
        
        filepath = RunContext.get_output_path(filename)

        condition = ""
        for i in range(0, len(self.tarDrug)):
            condition = condition + " drugname like '" + self.tarDrug[i] + "' "
            if i < len(self.tarDrug) - 1:
                condition = condition + "or"
        
        sql = "select drugname,count(drugname) as cnt from (select * from drug where primaryid in (select primaryid from drug where (" + condition + ")) ) as tar1 where role_cod in ('I','C') group by drugname order by cnt desc"
        res = self.db.executeSQL(sql)
        self._generate_table(res, filepath)
        print("联合用药统计完成！文件名为：", filepath)

    def _generate_table(self, res, filename):
        """
        将sql查询结果写入excel
        
        优化：使用pandas替代xlwt，保持与其他方法一致
        """
        if not res:
            print("查询结果为空")
            return False
        
        # 删除已存在的文件
        if os.path.exists(filename):
            os.remove(filename)
        
        # 使用pandas生成Excel
        df = pd.DataFrame(res, columns=['药物名称', '数量'])
        df.to_excel(filename, sheet_name='Sheet1', index=False, engine='openpyxl')
        
        if os.path.exists(filename):
            print("生成excel成功")
            return True
        else:
            print("生成excel失败")
            return False
    
    # 保留原方法名以兼容可能的外部调用
    def generate_table(self, res, filename):
        """兼容原接口"""
        return self._generate_table(res, filename)

    def nameGet(self, sql):
        """
        从MedDRA数据库获取名称
        
        保留此方法以兼容可能的外部调用
        优化：使用缓存连接
        """
        rs = self._meddra_cache.execute_query(sql)
        if rs:
            return str(rs[0])
        raise ValueError("Query returned no results")

    def selectPTSOCinfo(self, pt):
        """
        调用sqliteDB模块，查询PT的中文名和SOC信息
        
        优化：使用缓存，同一个PT只查询一次
        """
        # ===== P0优化：检查本地缓存 =====
        if pt in self._pt_info_cache:
            return self._pt_info_cache[pt]
        
        # ===== P0优化：使用全局MedDRA缓存查询 =====
        result = self._meddra_cache.get_pt_info(pt)
        
        # 存入本地缓存
        self._pt_info_cache[pt] = result
        
        return result

    def resGet(self, pt):
        """获取常规信号结果"""
        PTcn, SOC, SOCcn = self.selectPTSOCinfo(pt)
        a, b, c, d = self.stat.abcd_Tab(pt)
        algo = Algorithm(a, b, c, d)
        RORMsg = list(map(str, algo.RORMethod()))
        PRRMsg = list(map(str, algo.PRRMethod()))
        BCPNNMsg = list(map(str, algo.BCPNNMethod()))
        YulesQMsg = list(map(str, algo.YulesQMethod()))
        PoissonMsg = list(map(str, algo.PoissonMethod()))
        ChiSquareMsg = list(map(str, algo.Chi_squareMethod()))
        sigAllAccess = ['否']
        if RORMsg[-1] == '是' and PRRMsg[-1] == '是' and BCPNNMsg[-1] == '是' and YulesQMsg[-1] == '是' and PoissonMsg[-1] == '是' and ChiSquareMsg[-1] == '是':
            sigAllAccess = ['是']
        if ',' in pt:
            pt = pt.replace(',', '，')
        lsFr = list(map(str, [PTcn, SOC, SOCcn, a, b, c, d]))
        resls = lsFr + RORMsg + PRRMsg + BCPNNMsg + YulesQMsg + PoissonMsg + ChiSquareMsg + sigAllAccess
        return resls

    def resGet_sex(self, pt):
        """获取性别差异化信号结果"""
        # ===== P0优化：会命中缓存，不会重复查询 =====
        PTcn, SOC, SOCcn = self.selectPTSOCinfo(pt)
        a, b, c, d = self.stat.abcd_Tab_sex(pt)
        algo = Algorithm(a, b, c, d)
        RORMsg_sex = list(map(str, algo.RORMethodSex()))
        SexJudge = ['']
        if RORMsg_sex[-1] == '是':
            if float(RORMsg_sex[0]) > 1:
                SexJudge = ['女']
            else:
                SexJudge = ['男']
        if ',' in pt:
            pt = pt.replace(',', '，')
        lsFr_sex = list(map(str, [PTcn, SOC, SOCcn, a, b, c, d]))
        resls_sex = lsFr_sex + RORMsg_sex + SexJudge
        return resls_sex

    def resGet_reg(self, pt, region):
        """获取地区差异化信号结果"""
        # ===== P0优化：会命中缓存，不会重复查询 =====
        PTcn, SOC, SOCcn = self.selectPTSOCinfo(pt)
        a, b, c, d = self.stat.abcd_Tab_region(pt, region=region)
        algo = Algorithm(a, b, c, d)
        RORMsg_reg = list(map(str, algo.RORMethodReg()))
        RegJudge = ['']
        if RORMsg_reg[-1] == '是':
            if float(RORMsg_reg[0]) > 1:
                RegJudge = ['目标地区']
            else:
                RegJudge = ['其他地区']
        if ',' in pt:
            pt = pt.replace(',', '，')
        lsFr_reg = list(map(str, [PTcn, SOC, SOCcn, a, b, c, d]))
        resls_reg = lsFr_reg + RORMsg_reg + RegJudge
        return resls_reg

    def resGet_age(self, pt, age_grp='E'):
        """获取年龄差异化信号结果"""
        # ===== P0优化：会命中缓存，不会重复查询 =====
        PTcn, SOC, SOCcn = self.selectPTSOCinfo(pt)
        a, b, c, d = self.stat.abcd_Tab_age(pt, age_grp=age_grp)
        algo = Algorithm(a, b, c, d)
        RORMsg_age = list(map(str, algo.RORMethodAge()))
        AgeJudge = ['']
        if RORMsg_age[-1] == '是':
            if float(RORMsg_age[0]) > 1:
                AgeJudge = ['年龄组' + age_grp]
            else:
                AgeJudge = ['其他']
        if ',' in pt:
            pt = pt.replace(',', '，')
        lsFr_age = list(map(str, [PTcn, SOC, SOCcn, a, b, c, d]))
        resls_age = lsFr_age + RORMsg_age + AgeJudge
        return resls_age

    def main(self, file_final, age_grp='E', region='CN'):
        """主流程：生成CSV并合并到Excel"""
        print("药品-不良反应信号挖掘开始......")
        with open('SignalJudgeResults.csv', 'w', encoding='utf-8') as f1:
            colName = '目标药品,目标PT,PT中文,SOC,SOC中文,a,b,c,d,ROR值,ROR95%下限,ROR95%上限,ROR信号是否生成,PRR值,卡方值,PRR信号是否生成,IC-2SD,BCPNN信号是否生成,Q值,Q95%下限,Q95%上限,Yule\'s Q信号是否生成,泊松概率,泊松概率信号是否生成,卡方值,卡方信号是否生成,六种信号是否均生成'
            f1.write(colName + '\n')
        with open('SignalJudgeResults.csv', 'a', encoding='utf-8') as f1:
            for pt in self.ptInfo:
                pt = pt.strip()
                try:
                    resls = self.resGet(pt)
                    if len(resls) == len(colName.split(',')):
                        f1.write(",".join(resls) + '\n')
                        print(pt)
                except Exception as e:
                    continue
        print("药品-不良反应信号挖掘完成！")

        print("性别差异化信号挖掘开始......")
        with open('SignalJudgeResults_sex.csv', 'w', encoding='utf-8') as f2:
            colName_sex = '目标药品,目标PT,PT中文,SOC,SOC中文,女性患者PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的性别'
            f2.write(colName_sex + '\n')
        with open('SignalJudgeResults_sex.csv', 'a', encoding='utf-8') as f2:
            for pt in self.ptInfo:
                try:
                    resls_sex = self.resGet_sex(pt)
                    if len(resls_sex) == len(colName_sex.split(',')):
                        f2.write(",".join(resls_sex) + '\n')
                        print(pt)
                except:
                    continue
        print("性别差异化信号挖掘完成！")

        print("年龄差异化信号挖掘开始......")
        with open('SignalJudgeResults_age.csv', 'w', encoding='utf-8') as f4:
            colName_age = '目标药品,目标PT,PT中文,SOC,SOC中文,目标年龄PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的年龄群体'
            f4.write(colName_age + '\n')
        with open('SignalJudgeResults_age.csv', 'a', encoding='utf-8') as f4:
            for pt in self.ptInfo:
                try:
                    resls_age = self.resGet_age(pt, age_grp)
                    if len(resls_age) == len(colName_age.split(',')):
                        f4.write(",".join(resls_age) + '\n')
                        print(pt)
                except:
                    continue
        print("年龄差异化信号挖掘完成！")

        print("地区差异化信号挖掘开始......")
        with open('SignalJudgeResults_reg.csv', 'w', encoding='utf-8') as f3:
            colName_reg = '目标药品,目标PT,PT中文,SOC,SOC中文,目标地区PT计数(a),b,c,d,ROR值,log2ROR,ROR信号是否生成,风险更高的地区'
            f3.write(colName_reg + '\n')
        with open('SignalJudgeResults_reg.csv', 'a', encoding='utf-8') as f3:
            for pt in self.ptInfo:
                try:
                    resls_reg = self.resGet_reg(pt, region)
                    if len(resls_reg) == len(colName_reg.split(',')):
                        f3.write(",".join(resls_reg) + '\n')
                        print(pt)
                except:
                    continue
        print("地区差异化信号挖掘完成")

        # 读取CSV并合并到Excel
        df1 = pd.read_csv('SignalJudgeResults.csv', encoding='utf-8')
        df2 = pd.read_csv('SignalJudgeResults_sex.csv', encoding='utf-8')
        df4 = pd.read_csv('SignalJudgeResults_age.csv', encoding='utf-8')
        
        with pd.ExcelWriter(file_final, engine='openpyxl') as f:
            df1.to_excel(f, sheet_name='药品-不良反应信号挖掘', index=False)
            df2.to_excel(f, sheet_name='性别差异化', index=False)
            df4.to_excel(f, sheet_name='年龄差异化', index=False)
        print('Successfully!')

    def getDf(self, age_grp, region):
        """
        遍历statistics1.py得到的PT列表，对每个PT分别调用resGet(常规信号)和resGet_sex/resGet_age/resGet_reg(差异化信号)方法
        
        优化：
        1. 添加进度显示
        2. PT信息只查询一次，四种信号复用缓存
        """
        print("信号挖掘开始......")
        
        total_pts = len(self.ptInfo)
        processed = 0
        errors = 0
        
        for pt in self.ptInfo:
            pt = pt.strip()
            processed += 1
            
            # ===== P0优化：显示进度 =====
            if processed % 100 == 0 or processed == total_pts:
                cache_stats = self._meddra_cache.get_cache_stats()
                print(f"  进度: {processed}/{total_pts} ({100*processed/total_pts:.1f}%) | 缓存PT数: {cache_stats['cached_items']}")
            
            # 常规信号
            try:
                resls = self.resGet(pt)
                if len(resls) == len(self.colName):
                    self.ptsigDf.loc[pt] = resls
            except Exception as e:
                errors += 1
                continue
            
            # 性别差异化信号（会命中缓存）
            try:
                resls_sex = self.resGet_sex(pt)
                if len(resls_sex) == len(self.colName_sex):
                    self.sexsigDf.loc[pt] = resls_sex
            except:
                continue
            
            # 年龄差异化信号（会命中缓存）
            try:
                resls_age = self.resGet_age(pt, age_grp)
                if len(resls_age) == len(self.colName_age):
                    self.agesigDf.loc[pt] = resls_age
            except:
                continue
            
            # 地区差异化信号（会命中缓存）
            try:
                resls_reg = self.resGet_reg(pt, region)
                if len(resls_reg) == len(self.colName_reg):
                    self.ctysigDf.loc[pt] = resls_reg
            except:
                continue
        
        # ===== P0优化：显示最终统计 =====
        cache_stats = self._meddra_cache.get_cache_stats()
        print(f"  信号挖掘完成！")
        print(f"  - 处理PT总数: {total_pts}")
        print(f"  - MedDRA缓存命中: {cache_stats['cached_items']} 个PT（原本需要 {total_pts * 4} 次查询，现在只需 {cache_stats['cached_items']} 次）")
        if errors > 0:
            print(f"  - 处理错误: {errors} 个PT")
        
        return self.ptsigDf, self.sexsigDf, self.agesigDf, self.ctysigDf

    def toExcel(self, ptsigDf, sexsigDf, agesigDf, ctysigDf):
        """导出结果到Excel"""
        ISOTIMEFORMAT = '%m%d%H%M'
        theTime = datetime.datetime.now().strftime(ISOTIMEFORMAT)
        filename = "&".join(self.tarDrug) + str(theTime) + "signal.xlsx"
        
        filepath = RunContext.get_output_path(filename)

        dic = {
            '药品-不良反应信号挖掘': ptsigDf,
            '性别差异化信号挖掘': sexsigDf,
            '年龄差异化信号挖掘': agesigDf,
            '国家差异化信号挖掘': ctysigDf
        }
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            for sheetname in dic:
                dic[sheetname].to_excel(writer, sheet_name=sheetname)
                print(sheetname + "完成！")
        
        print("信号挖掘完成！文件名为：", filepath)


if __name__ == "__main__":

    tarDrugs = input("请输入目标药物名称（以英文逗号分隔）：").split(',')

    RunContext.init(tarDrugs)
    
    marketDate = [
        input("请输入药物上市时间起始时间，如：2019-01-01，如不需要根据上市时间进行判断请直接输入回车："),
        input("请输入药物上市时间结束时间，如：2019-01-01，如不需要根据上市时间进行判断请直接输入回车：")
    ]
    sex = input("请输入性别，如：F/M，如不需要根据性别进行判断请直接输入回车：")
    indi = input("请输入适应症（以英文逗号分隔），如不需要根据适应症进行判断请直接输入回车：").split(',')
    age = [
        input("请输入起始年龄及其单位（以英文逗号分隔），如：60,YR，如不需要根据年龄进行判断请直接输入回车：").split(','),
        input("请输入结束年龄及其单位（以英文逗号分隔），如：70,YR，如不需要根据年龄进行判断请直接输入回车：").split(',')
    ]

    if age != [[''], ['']]:
        flag = 2 if len(age[0]) == 2 and len(age[1]) == 2 else 0 if len(age[1]) == 2 else 1
        if flag != 2:
            age[flag] = [str(flag * 200), 'YR']
        age_wgt = {'HR': 1, 'DY': 24, 'WK': 24 * 7, 'MON': 24 * 30, 'YR': 24 * 30 * 12, 'DEC': 24 * 30 * 12 * 10}
        proc_age = [[[key] for key in age_wgt] for _ in range(2)]
        age = [[int(age[i][0]), age[i][1]] for i in range(2)]

        if age_wgt[age[1][1]] > age_wgt[age[0][1]]:
            age[1][0] = age[1][0] * age_wgt[age[1][1]] / age_wgt[age[0][1]]
            age[1][1] = age[0][1]

        for i in range(2):
            crt_cod = age[i][1]
            for codls in proc_age[i]:
                cod = codls[0]
                codls.append(age[i][0] * age_wgt[crt_cod] / age_wgt[cod])
        age = proc_age

    # 调用统计函数，输出统计计数信息和PT计数
    file = fda_stat.StatsIntoExcel(tarDrugs, marketDate, sex, indi, age)

    handler = SignalJudge(
        dbName='faers',
        file=file,
        tarDrugs=tarDrugs,
        marketDate=marketDate,
        sex=sex,
        indi=indi,
        age=age
    )
    
    # 联合用药统计
    handler.combineStat()
    
    # 信号挖掘
    age_grp = 'E'
    region = 'CA'
    ptsigDf, sexsigDf, agesigDf, ctysigDf = handler.getDf(age_grp, region)
    handler.toExcel(ptsigDf, sexsigDf, agesigDf, ctysigDf)