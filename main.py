import os
import glob

from dotenv import load_dotenv
from pathlib import Path
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine

def fix_dollars(string):
    if type(string) == float:
        return string
    elif string == 'Missing':
        return 0.0

    parts = string.split('$')
    if len(parts) >= 1:
        return float(parts[1])
    return float(parts[0])

def fix_percentage(string):
    if type(string) == float:
        return string
    return float(string.split('%')[0])

def fix_date(string):
    return datetime.strptime(string, '%m/%d/%Y').date()


class DataHandler:
    def __init__(self):
        load_dotenv()
        self.base_dir = Path(__file__).resolve().parent
        self.db_name = os.environ.get('DB_NAME')
        self.db_url = os.environ.get('DB_URL')
        self.db_user = os.environ.get('DB_USER')
        self.db_password = os.environ.get('DB_PASSWORD')

        self.engine = create_engine(f'postgresql://{self.db_user}:{self.db_password}@{self.db_url}/{self.db_name}')


    def read_db_to_df(self):
        df = pd.read_sql_query(f'SELECT * FROM lots', con=self.engine)
        return df

    def write_lots_df_to_db(self):
        self.lots.to_sql(
        name='lots',
        con=self.engine,
        if_exists='replace',
        index=False
        )

    def _csv_preper(self, file_path):
        ticker = ''
        with open(file_path) as f:
            first_line = f.readline()
            first_word = first_line.split(' ')[0]
            if first_word[0] == '"':
                ticker = first_word.split('"')[1]
            else:
                ticker = first_word
        df = pd.read_csv(file_path, skiprows=2)
        df.columns = [
            'open_date',
            'quantity',
            'price',
            'cost_per_share',
            'market_value',
            'cost_basis',
            'gain_loss',
            'gain_loss_percent',
            'holding_period'
        ]
        df = df[df['open_date'] != 'Total']
        df['open_date'] = df['open_date'].apply(lambda x: fix_date(x))
        df['price'] = df['price'].apply(lambda x: fix_dollars(x))
        df['cost_per_share'] = df['cost_per_share'].apply(lambda x: fix_dollars(x))
        df['market_value'] = df['market_value'].apply(lambda x: fix_dollars(x))
        df['cost_basis'] = df['cost_basis'].apply(lambda x: fix_dollars(x))
        df['gain_loss'] = df['gain_loss'].apply(lambda x: fix_dollars(x))
        df['gain_loss_percent'] = df['gain_loss_percent'].apply(lambda x: fix_percentage(x))
        df['symbol'] = ticker
        df.fillna(0, inplace=True)
        return df

    def compile_lots(self):
        lots_path = 'lots/'
        full_path = glob.glob(os.path.join(lots_path, '*.csv'))
        self.lots = pd.concat((self._csv_preper(f) for f in full_path), ignore_index=True)

    def summarize_gains(self):
        self.long_term = self.lots[self.lots['holding_period'] == 'Long Term'].groupby('symbol')['gain_loss'].sum()
        self.short_term = self.lots[self.lots['holding_period'] == 'Short Term'].groupby('symbol')['gain_loss'].sum()
        self.long_term.to_sql(
            name='sum_long_term_gains',
            con=self.engine,
            if_exists='replace',
            index=False
        )
        self.short_term.to_sql(
            name='sum_short_term_gains',
            con=self.engine,
            if_exists='replace',
            index=False
        )
        print(f'Total Short-Term Gains:\n ${self.short_term.sum():,.2f}')
        print(f'Total Long-Term Gains:\n ${self.long_term.sum():,.2f}')
        print()

    def calculate_annualized_return(self):
        pass

if  __name__=='__main__':
    connector = DataHandler()
    connector.compile_lots()
    connector.write_lots_df_to_db()
    df = connector.read_db_to_df()
    connector.summarize_gains()
