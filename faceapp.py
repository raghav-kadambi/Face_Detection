#!/usr/bin/env python

import cv2
import matplotlib.pyplot as plt
import math
import numpy as np  # not used yet
import os  # not used yet
import defopt
import json
import mysql.connector
from mysql.connector import errorcode
from datetime import date, datetime, timedelta
from typing import List, Set, Dict, Tuple, Optional
from pathlib import Path


# database connection configuration
CONFIG = {
    "user": "root",
    "password": "Learn2#Sql",
    "host": "localhost",
    "raise_on_warnings": True,
}


# Database table definitions, Data manipulation statements and Queries
DB_NAME = "faces"
TABLES = {}

TABLES["videos"] = (
    "CREATE TABLE `videos` ("
    "  `vid_id` int(11) NOT NULL AUTO_INCREMENT,"
    "  `vid_name` varchar(128) NOT NULL,"
    "  `date` date NOT NULL,"
    "  `vid_fname` varchar(128) NOT NULL,"
    "  PRIMARY KEY (`vid_id`), UNIQUE KEY `vid_name` (`vid_name`)"
    ") ENGINE=InnoDB"
)

ADD_VIDEO = "INSERT INTO videos (date, vid_name, vid_fname) VALUES (%s, %s, %s)"

QUERY_VIDEO = "SELECT vid_id, vid_fname FROM videos WHERE vid_name = %s"

QUERY_ALL_VIDEOS = "SELECT vid_id, vid_name, vid_fname FROM videos "

TABLES["images"] = (
    "CREATE TABLE `images` ("
    "  `vid_id` int(11) NOT NULL,"
    "  `img_id` int(11) NOT NULL AUTO_INCREMENT,"
    "  `img_fname` varchar(128) NOT NULL,"
    "  `faces_pos` varchar(2048),"
    "  PRIMARY KEY (`vid_id`,`img_id`), UNIQUE KEY `img_id` (`img_id`), UNIQUE KEY `img_fname` (`img_fname`)"
    ") ENGINE=InnoDB"
)

ADD_IMAGE = "INSERT INTO images " "(vid_id, img_fname) " "VALUES (%s, %s)"

QUERY_IMAGES = (
    "SELECT vid_id, img_id, img_fname, faces_pos FROM images WHERE vid_id = %s"
)

UPDATE_IMAGE = "UPDATE images SET faces_pos = %s WHERE vid_id = %s AND img_fname = %s"

DROP_DATABASE = "DROP DATABASE %s"


def sql_connect(dbname: str = None):
    """
    Create a connection to the database
    :param dbname: name of the database
    :return: DB connection
    """
    # modify the database name
    if dbname is not None:
        CONFIG["database"] = dbname
    try:
        cnx = mysql.connector.connect(**CONFIG)
    except mysql.connector.Error as err:
        if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            print("Something is wrong with your user name or password")
        elif err.errno == errorcode.ER_BAD_DB_ERROR:
            print("Database does not exist")
        else:
            print(err)
    else:
        return cnx


def create_database(cnx, dbname):
    """
    Create a database
    :param cnx: database connection
    :param dbname: name of the database
    :return:
    """
    try:
        with cnx.cursor() as cursor:
            cursor.execute(
                "CREATE DATABASE {} DEFAULT CHARACTER SET 'utf8'".format(dbname)
            )
    except mysql.connector.Error as err:
        if err.errno == errorcode.ER_DB_CREATE_EXISTS:
            print("{} database already exists".format(dbname))
        else:
            print(err.msg)


def delete_database(cnx, dbname):
    """
    Delete a database
    :param cnx: database connection
    :param dbname: name of the database
    :return:
    """
    try:
        with cnx.cursor() as cursor:
            cursor.execute("DROP DATABASE {}".format(dbname))
    except mysql.connector.Error as err:
        if err.errno == errorcode.ER_DB_CREATE_EXISTS:
            print("Database {}  already exists".format(dbname))
        else:
            print(err.msg)


def create_tables(cnx, dbname, tables):
    """
    Create tables
    :param cnx: database connection
    :param dbname: name of the database
    :param tables: list of tables with definitions
    :return:
    """
    with cnx.cursor() as cursor:
        for table_name in tables:
            table_def = tables[table_name]
            try:
                cursor.execute("USE {}".format(dbname))
                cursor.execute(table_def)
            except mysql.connector.Error as err:
                if err.errno == errorcode.ER_TABLE_EXISTS_ERROR:
                    print("Table {} already exists.".format(table_name))
                else:
                    print(err.msg)
            else:
                print("created table {}: in the {} datbase".format(table_name, dbname))
    cnx.commit()


def add_video(cnx, name: str, fname: str):
    """
    Add a video
    :param cnx: database connection
    :param name: name of the video
    :param fname: user provided file name for the video
    :return:
    """
    # Insert new video
    today = datetime.now().date()
    with cnx.cursor() as cursor:
        data_video = (today, name, fname)
        cursor.execute(ADD_VIDEO, data_video)
        cnx.commit()
        print("Added video {}".format(name))


def get_video_props(cnx, name: str):
    """
    Get video properties
    :param cnx: database connection
    :param name: name of the video
    :return: video id and file name
    """
    # Query Video properties
    with cnx.cursor() as cursor:
        cursor.execute(QUERY_VIDEO, tuple([name]))
        for vid_id, vid_fname in cursor:
            return (vid_id, vid_fname)
    return (None, None)


def get_videos(cnx):
    """
    Get list of all videos
    :param cnx: database connection
    :return: list of videos
    """
    # Query List of Videos
    with cnx.cursor() as cursor:
        cursor.execute(QUERY_ALL_VIDEOS)
        videos = list(cursor)
        return videos


def add_images(cnx, vid_name: str, img_fnames: List[str]):
    """
    Add images to database
    :param cnx: database connection
    :param vid_name: name of the videos
    :param img_fnames: list of image file names
    :return:
    """
    # Insert Images
    vid_id, vid_fname = get_video_props(cnx, vid_name)
    with cnx.cursor() as cursor:
        for img_fname in img_fnames:
            data_image = (vid_id, img_fname)
            cursor.execute(ADD_IMAGE, data_image)
    cnx.commit()


def get_images(cnx, vid_name: str):
    """
    Get images for a video
    :param cnx: database connection
    :param vid_name: name of the video
    :return: list of images
    """
    # Get the images
    vid_id, vid_fname = get_video_props(cnx, vid_name)
    img_props = None
    with cnx.cursor() as cursor:
        cursor.execute(QUERY_IMAGES, tuple([vid_id]))
        img_props = list(cursor)
    return img_props


def detect_faces(img_fname: str):
    """
    Detect faces in an image
    :param img_fname: file name of the image
    :return: detected objects are returned as a list of rectangles
    """
    face_image = cv2.imread(img_fname)
    grey_img = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
    plt.figure(figsize=(20, 10))
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    faces_pos = face_cascade.detectMultiScale(grey_img, scaleFactor=1.1, minNeighbors=5)
    print(faces_pos, len(faces_pos))
    return faces_pos


def update_image(cnx, vid_id: str, img_fname: str, faces_pos: str):
    """
    Update image with the detected faces information
    :param cnx: database connection
    :param vid_id: video id
    :param img_fname: file name of the image
    :param faces_pos: face position information
    :return:
    """
    with cnx.cursor() as cursor:
        cursor.execute(UPDATE_IMAGE, (faces_pos, vid_id, img_fname))
        cnx.commit()

def cmd_init_database():
    """
    Create database and tables
    :return:
    """
    cnx = sql_connect()
    create_database(cnx, DB_NAME)
    create_tables(cnx, DB_NAME, TABLES)


def cmd_deinit_database():
    """
    Delete database
    :return:
    """
    cnx = sql_connect()
    delete_database(cnx, DB_NAME)


def cmd_process_image(vid_name: str, img_fname: str):
    """
    Process the Image of the video
    :param vid_name: User given name to the video
    :param img_fname: File name of the video
    :return:
    """
    cnx = sql_connect(DB_NAME)
    vid_id, vid_fname = get_video_props(cnx, vid_name)
    faces_pos = detect_faces(img_fname)
    if len(faces_pos):
        print("{} faces detected in {}".format(len(faces_pos), img_fname))
        faces_json = json.dumps(faces_pos.tolist())
        update_image(cnx, vid_id, img_fname, faces_json)
    else:
        print("No faces detected in {}".format(img_fname))


def cmd_add_video(name: str, fname: str):
    """
    Add a video  with given name and file name
    :param name: User given name to the video
    :param fname: File name of the video
    :return:
    """

    cnx = sql_connect(DB_NAME)
    add_video(cnx, name, fname)


def video_to_frames(vid_fname: str, output_dir: str):
    """
    Create images from the video and save the images to the output directory
    :param vid_fname: file name of the video
    :param output_dir: output directory for storing frames
    :return img_fnames: list of image file names
    """

    vidcap = cv2.VideoCapture(vid_fname)
    count = 0
    img_fnames = []
    stem = Path(vid_fname).stem
    id_img = 1
    while vidcap.isOpened():
        success, image = vidcap.read()
        if success:
            # sample every 50th image
            if count % 50 == 0:
                fname = os.path.join(output_dir, "%s-%d.jpg") % (stem, id_img)
                id_img += 1
                # delete existing file
                file_path = Path(fname)
                file_path.unlink(missing_ok=True)

                cv2.imwrite(fname, image)
                img_fnames.append(fname)
            count += 1
        else:
            break
    cv2.destroyAllWindows()
    vidcap.release()
    return img_fnames


def cmd_list_videos():
    """
    Print list of all videos
    :param img_fname: file name of the image
    :return:
    """
    cnx = sql_connect(DB_NAME)
    vids = get_videos(cnx)
    print(vids)


def cmd_add_images(vid_name: str):
    """
    Create images from the video and add the list of images
    to the database
    :param vid_name: name of video
    :return:
    """
    cnx = sql_connect(DB_NAME)
    vid_id, vid_fname = get_video_props(cnx, vid_name)
    img_fnames = video_to_frames(vid_fname, ".")
    cnx = sql_connect(DB_NAME)
    add_images(cnx, vid_name, img_fnames)


def cmd_list_images(vid_name: str):
    """
    List images from the given video
    :param vid_name: name of video
    :return:
    """
    cnx = sql_connect(DB_NAME)
    img_props = get_images(cnx, vid_name)
    for prop in img_props:
        print(prop)


def cmd_show_faces(vid_name: str, img_fname: str):
    """
    Display the image with detected faces
    :param vid_name: name of videos
    :param img_fname: file name of images
    :return:
    """
    cnx = sql_connect(DB_NAME)
    img_props = get_images(cnx, vid_name)
    for vid_id, img_id, name, faces_pos in img_props:
        if name == img_fname:
            pos = json.loads(faces_pos)
            face_image = cv2.imread(img_fname)
            for (x, y, w, h) in pos:
                cv2.rectangle(face_image, (x, y), (x + w, y + h), (0, 0, 255), 2)
            plt.figure(figsize=(20, 10))
            plt.imshow(cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB))
            plt.show()


if __name__ == "__main__":

    # nicer function name for testing
    defopt.run(
        [
            cmd_init_database,
            cmd_deinit_database,
            cmd_add_video,
            cmd_list_videos,
            cmd_add_images,
            cmd_list_images,
            cmd_process_image,
            cmd_show_faces,
            video_to_frames,
        ]
    )
