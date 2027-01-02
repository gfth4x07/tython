from math import inf as math_inf
from datetime import datetime, timedelta, timezone

from tython import contas
from tython.notificacoes import criar_notificacao

VALIDADE = timedelta(days=182)            # cerca de 6 meses
INTERVALO_LEMBRETE = timedelta(days=15)


'''
disponibilidade é uma lista de intervalos [inicio, fim] ordenados.
com inicio e fim sendo inteiros de epoch sobre a primeira semana de 1970.
disponibilidade = [[inicio-1,fim-1], [inicio-2,fim-2], ...]
COM inicio-1 < fim-1 < inicio-2 < fim-2 < ...

poli_disponibilidade é uma lista de [número, [inico,fim]]
poli_disp = [[cont-1,[inicio-1,fim-1]], [cont-2,[inicio-2,fim-2]], ...]
SENDO cont-i significa quantas pessoas têm naquele intervalo
COM inicio-1 < fim-1 < inicio-2 < fim-2 < ...
MAS pode ser ordenada pela contagem usando a função sorted(poli_disp) ou o método .sort()

a função union_count_disps recebe várias disponibilidades e devolve uma poli_disp
com quantas disponibilidades foram contadas no intervalo.
'''

class DispsVazia(Exception):
    pass

class UserDispVazia(Exception):
    pass

def union_count_2_disp(disp1,disp2):
    ''' Recebe duas disponibilidades e devolve uma poli-disponibilidade
    contendo uma partição da união e a quantidade em cada intervalo 
    '''
    poli_disp = []
    if not(disp1 or disp2):  # Verifica se os dois estão vazio
        return []
    if bool(disp1) ^ bool(disp2) :       # Verifica se algum é vazio
        not_empty = disp1 if bool(disp1) else disp2
        for i in not_empty:
            poli_disp.append([1,i])
        return poli_disp
    else:                    # Caos os dois tenham conteúdo
        i = 0
        j = 0
        ini_1, fim_1 = disp1[i]
        ini_2, fim_2 = disp2[j]
        while i < len(disp1) or j < len(disp2):
            # Esse while vai varrer os dois arrays e a cada passada adiciona um intervalo e sua contagem.
            val_ord = sorted({ini_1, fim_1, ini_2, fim_2})
            minimo = val_ord[0]
            ante_minimo = val_ord[1]

            intervalo = [minimo,ante_minimo]
            count = 0

            if ini_1 == minimo and fim_1 == ante_minimo:
                count += 1
                i += 1
                try:
                    ini_1, fim_1 = disp1[i]
                except IndexError:
                    ini_1, fim_1 = math_inf, math_inf
            elif ini_1 == minimo and fim_1 > ante_minimo:
                count += 1
                ini_1 = ante_minimo

            if ini_2 == minimo and fim_2 == ante_minimo:
                count += 1
                j += 1
                try:
                    ini_2, fim_2 = disp2[j]
                except IndexError:
                    ini_2, fim_2 = math_inf, math_inf
            elif ini_2 == minimo and fim_2 > ante_minimo:
                count += 1
                ini_2 = ante_minimo

            poli_disp.append([count,intervalo])

        return poli_disp

def union_count_poli_disp_and_disp(poli_disp,disp):
    ''' Recebe uma poli-disponibilidades e uma disponibilidade e 
    devolve uma poli-disponibilidade incluindo a disponibilidade dada. 
    '''
    new_poli_disp = []
    if (poli_disp == [] and  disp == []):  # Verifica se os dois estão vazio
        return []
    if poli_disp == []:
        for i in disp:
            new_poli_disp.append([1,i])
        return new_poli_disp
    if disp == []:
        return poli_disp
    else:                                  # Caos os dois tenham conteúdo
        i = 0
        j = 0
        count_poli, [ini_1, fim_1]  = poli_disp[i]
        ini_2, fim_2 = disp[j]
        while i < len(poli_disp) or j < len(disp):
            # Esse while vai varrer os dois arrays e a cada passada adiciona um intervalo e sua contagem.
            val_ord = sorted({ini_1, fim_1, ini_2, fim_2})
            minimo = val_ord[0]
            ante_minimo = val_ord[1]

            intervalo = [minimo,ante_minimo]
            count = 0

            if ini_1 == minimo and fim_1 == ante_minimo:
                count += count_poli
                i += 1
                try:
                    count_poli,[ini_1, fim_1]  = poli_disp[i]
                except IndexError:
                    count_poli, ini_1, fim_1  = 0, math_inf, math_inf
            elif ini_1 == minimo and fim_1 > ante_minimo:
                count += count_poli
                ini_1 = ante_minimo

            if ini_2 == minimo and fim_2 == ante_minimo:
                count += 1
                j += 1
                try:
                    ini_2, fim_2 = disp[j]
                except IndexError:
                    ini_2, fim_2 = math_inf, math_inf
            elif ini_2 == minimo and fim_2 > ante_minimo:
                count += 1
                ini_2 = ante_minimo
            new_poli_disp.append([count,intervalo])
        return new_poli_disp

def union_count_disps(a,b,*args):
    ''' Essa função recebe várias disponibilidades e retorna uma poli_disp con
    '''
    result = union_count_2_disp(a,b)
    for disp in args:
        result = union_count_poli_disp_and_disp(result,disp)
    if result == []:
            raise DispsVazia
    return result

def in_count_disp_and_poli_disp(disp,poli_disp):
    ''' Recebe uma disponibilidade e uma poli-disponibilidades e
    devolve uma poli_disp contendo apenas intervalos contidos em disp. 
    '''
    new_poli_disp = []
    if disp == []:
        raise UserDispVazia
    if poli_disp == []:
        raise DispsVazia
    else:                                  # Caos os dois tenham conteúdo
        i = 0
        j = 0
        count_poli, [ini_1, fim_1]  = poli_disp[i]
        ini_2, fim_2 = disp[j]
        while i < len(poli_disp) or j < len(disp):
            # Esse while vai varrer os dois arrays e a cada passada adiciona um intervalo e sua contagem.
            val_ord = sorted({ini_1, fim_1, ini_2, fim_2})
            minimo = val_ord[0]
            ante_minimo = val_ord[1]

            intervalo = [minimo,ante_minimo]

            # Só adiciona se o intervalo pertence aos dois.
            if (ini_1 == minimo and fim_1 >= ante_minimo) and (ini_2 == minimo and fim_2 >= ante_minimo):
                new_poli_disp.append([count_poli,intervalo])
            #Continua percorrendo os intervalos
            if ini_1 == minimo and fim_1 == ante_minimo:
                i += 1
                try:
                    count_poli,[ini_1, fim_1]  = poli_disp[i]
                except IndexError:
                    count_poli, ini_1, fim_1  = 0, math_inf, math_inf
            elif ini_1 == minimo and fim_1 > ante_minimo:
                ini_1 = ante_minimo

            if ini_2 == minimo and fim_2 == ante_minimo:
                j += 1
                try:
                    ini_2, fim_2 = disp[j]
                except IndexError:
                    ini_2, fim_2 = math_inf, math_inf
            elif ini_2 == minimo and fim_2 > ante_minimo:
                ini_2 = ante_minimo

        return new_poli_disp


def format_interval(inicio,fim):
    '''recebe um intervalo epoch e devolve uma string do dia da semana e horários correspondentes'''
    wkdy = {6:"Dom",0:"Seg",1:"Ter",2:"Qua",3:"Qui",4:"Sex",5:"Sab"}
    ini_utc = datetime.fromtimestamp(inicio, tz=timezone.utc)
    fim_utc = datetime.fromtimestamp(fim, tz=timezone.utc)
    muda_dia = "" if ini_utc.weekday() == fim_utc.weekday() else f"{wkdy[fim_utc.weekday()]}: "
    return f"{wkdy[ini_utc.weekday()]}: {ini_utc.strftime("%H:%M")} até {muda_dia}{fim_utc.strftime("%H:%M")}"

def format_poli_disp(poli_disp):
    ''' formata para escrita uma poli_disp'''
    s = ""
    l = [f"{count} interessandos entre {format_interval(*intervalo)}." for count, intervalo, in poli_disp]
    s = "\n".join(l)
    if s == "":
        s = "Não foi possível encontrar horário"
    return s


def _ler_data(texto):
    return datetime.strptime(texto, contas.FORMATO_DATA).replace(tzinfo=timezone.utc)


def verificar_disponibilidade(usuario):
    '''Envia um lembrete se `usuario` não tem disponibilidade ou não a atualiza
    há mais de 6 meses. Devolve True se enviou.'''
    conta = contas.ler_conta(usuario)
    if conta is None or conta["precisaTrocarSenha"]:
        return False

    atualizada = conta["disponibilidadeAtualizadaEm"]
    if not conta["disponibilidade"]:
        texto = ("Você ainda não tem horários cadastrados. "
                 "Cadastre sua disponibilidade na sua página.")
    elif atualizada is None:
        # Conta anterior a este campo: os 6 meses começam a contar agora.
        contas.registrar_data(usuario, "disponibilidadeAtualizadaEm")
        return False
    elif contas.agora() - _ler_data(atualizada) > VALIDADE:
        texto = ("Sua disponibilidade não é atualizada há mais de 6 meses. "
                 "Revise os horários na sua página e clique em Salvar.")
    else:
        return False

    ultimo = conta["lembreteDisponibilidadeEm"]
    if ultimo is not None and contas.agora() - _ler_data(ultimo) < INTERVALO_LEMBRETE:
        return False

    criar_notificacao(usuario, "lembrete_disponibilidade", texto)
    contas.registrar_data(usuario, "lembreteDisponibilidadeEm")
    return True
